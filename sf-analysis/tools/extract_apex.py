#!/usr/bin/env python3
"""Extract every assignment to a field of an SObject-typed variable from Apex source.

Usage: extract_apex.py <sobject> <src_root> <out_json>

For each assignment it records: file, line, enclosing method, the chain of enclosing
block headers (if / else if / else / for / while / try / method), and the statement.
Variables are resolved per method: a name counts as <sobject>-typed if it is declared
with that type, iterated as `for (<sobject> x : ...)`, or is `Trigger.new[..]` etc.
Also catches `new <sobject>(Field = value, ...)` constructors and `rec.put('Field', v)`.
"""
import json, os, re, sys

SOBJ = sys.argv[1]
ROOT = sys.argv[2]
OUT = sys.argv[3]

def strip_comments_and_strings(src):
    """Return src with comments blanked and string contents replaced, keeping offsets/newlines."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith('//', i):
            j = src.find('\n', i)
            j = n if j == -1 else j
            out.append(' ' * (j - i)); i = j
        elif src.startswith('/*', i):
            j = src.find('*/', i + 2)
            j = n if j == -1 else j + 2
            out.append(''.join(ch if ch == '\n' else ' ' for ch in src[i:j])); i = j
        elif c == "'":
            j = i + 1
            while j < n and src[j] != "'":
                j += 2 if src[j] == '\\' else 1
            j = min(j + 1, n)
            out.append("'" + 'S' * (j - i - 2) + "'" if j - i >= 2 else src[i:j]); i = j
        else:
            out.append(c); i += 1
    return ''.join(out)

T = re.escape(SOBJ)
DECL_RE = [
    re.compile(r'\bfor\s*\(\s*' + T + r'\s+(\w+)\s*:', re.I),
    re.compile(r'(?<![\w.<,])' + T + r'\s+(\w+)\s*(?:=|;|,|\))', re.I),
]
COLL_RE = re.compile(r'(?:List|Set)\s*<\s*' + T + r'\s*>\s+(\w+)|Map\s*<\s*\w+\s*,\s*' + T + r'\s*>\s+(\w+)|' + T + r'\s*\[\s*\]\s+(\w+)', re.I)
METHOD_RE = re.compile(r'^\s*(?:@\w+(?:\([^)]*\))?\s*)*(?:(?:public|private|global|protected|static|override|virtual|webservice|testmethod|abstract|with|without|sharing|inherited)\s+)*[\w<>,\s\[\].]+?\s+(\w+)\s*\([^;]*\)\s*$', re.S)

def analyse(path):
    raw = open(path, encoding='utf-8', errors='replace').read()
    clean = strip_comments_and_strings(raw)
    raw_lines = raw.split('\n')
    line_of = []  # offset -> line
    ln = 1
    for ch in clean:
        line_of.append(ln)
        if ch == '\n':
            ln += 1
    results = []
    stack = []  # list of (header, kind)
    last_if = {}  # depth -> header of the most recently closed if at that depth
    stmt_start = 0
    method_vars = {}  # method -> set(vars)
    coll_vars = {}
    trigger_file = path.endswith('.trigger')
    is_trigger_on = trigger_file and re.search(r'\btrigger\s+\w+\s+on\s+' + T + r'\b', clean, re.I)

    def cur_method():
        for h, k in reversed(stack):
            if k == 'method':
                return h
        return '<trigger>' if trigger_file else '<class>'

    def raw_text(a, b):
        # clean preserves offsets, so slice the raw source and drop comments
        s = raw[a:b]
        s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
        s = re.sub(r'//[^\n]*', ' ', s)
        return ' '.join(s.split()).lstrip('} ').strip()

    i, n = 0, len(clean)
    while i < n:
        c = clean[i]
        if c in '{};':
            seg = clean[stmt_start:i]
            seg_s = seg.strip()
            m = cur_method()
            vars_ = method_vars.setdefault(m, set())
            cvars = coll_vars.setdefault(m, set())
            for rx in DECL_RE:
                for mm in rx.finditer(seg + c):
                    vars_.add(mm.group(1))
            for mm in COLL_RE.finditer(seg):
                cvars.add(next(g for g in mm.groups() if g))
            if c == '{':
                hdr = ' '.join(raw_text(stmt_start, i).split())
                # method headers declare parameters
                kind = 'block'
                if re.match(r'^(?:\}\s*)?(else\s+if|if)\b', seg_s):
                    kind = 'if'
                elif re.match(r'^(?:\}\s*)?else\b', seg_s):
                    kind = 'else'
                elif re.match(r'^(for|while|do)\b', seg_s):
                    kind = 'loop'
                elif re.match(r'^(try|catch|finally)\b', seg_s) or re.match(r'^\}?\s*(catch|finally)', seg_s):
                    kind = 'try'
                elif METHOD_RE.match(seg_s) and not re.match(r'^(new|return)\b', seg_s) and '=' not in seg_s.split('(')[0]:
                    mm = METHOD_RE.match(seg_s)
                    if not re.match(r'.*\b(class|interface|enum)\b', seg_s):
                        kind = 'method'
                        hdr = mm.group(1)
                        method_vars.setdefault(hdr, set())
                        coll_vars.setdefault(hdr, set())
                        for rx in DECL_RE:
                            for p in rx.finditer(seg):
                                method_vars[hdr].add(p.group(1))
                        for p in COLL_RE.finditer(seg):
                            coll_vars[hdr].add(next(g for g in p.groups() if g))
                if re.search(r'\b(class|interface|enum)\b', seg_s.split('(')[0]):
                    kind = 'class'
                if kind in ('if', 'else') and re.match(r'^(?:\}\s*)?else\b', seg_s):
                    prev = last_if.get(len(stack))
                    if prev:
                        hdr = f'{hdr} [i.e. NOT: {prev}]'
                if re.search(r'=\s*new\s+[\w<>,\s]+\(?[^)]*\)?\s*$', seg_s) or seg_s.endswith('='):
                    kind = 'init'  # collection initialiser
                stack.append((hdr, kind))
                if kind in ('if', 'else', 'loop', 'block', 'try', 'init'):
                    # the "for (Lead x : ...)" decl inside header handled above
                    pass
            if c in ';}' or c == '{':
                cls_vars = method_vars.get('<class>', set()) | method_vars.get('<trigger>', set())
                cls_cvars = coll_vars.get('<class>', set()) | coll_vars.get('<trigger>', set())
                _scan_stmt(seg, stmt_start, i, vars_ | cls_vars, cvars | cls_cvars, results, stack, cur_method(), raw_text, line_of, is_trigger_on, path)
            if c == '}':
                if stack:
                    h, k = stack.pop()
                    if k == 'if':
                        # remember the condition so a following else can quote it
                        last_if[len(stack)] = re.sub(r'\s*\{\s*$', '', h)
            stmt_start = i + 1
        i += 1
    return results

ASSIGN_RE = re.compile(r'(?<![\w.])(\w+)((?:\s*\.\s*get\s*\([^;]*?\)|\s*\[[^\]]*\])?)\s*\.\s*(\w+)\s*([+\-]?=)(?!=)\s*(.+)$', re.S)
PUT_RE = re.compile(r'(?<![\w.])(\w+)\s*\.\s*put\s*\(\s*\'(S+)\'', re.S)
NEW_RE = re.compile(r'new\s+' + T + r'\s*\(', re.I)

def conds(stack):
    return [h for h, k in stack if k in ('if', 'else', 'loop', 'try')]

def _scan_stmt(seg, a, b, vars_, cvars, results, stack, method, raw_text, line_of, is_trigger_on, path):
    s = seg.strip()
    if not s:
        return
    text = raw_text(a, b)
    mm = ASSIGN_RE.match(s)
    if mm:
        var, accessor, field, op, _ = mm.groups()
        typed = var in vars_ or (accessor and var in cvars)
        if is_trigger_on and var.lower() == 'trigger' and accessor:
            typed = True
        if typed and field not in ('size',):
            results.append(dict(file=path, line=line_of[a + len(seg) - len(seg.lstrip())], method=method,
                                var=var, field=field, op=op, statement=text, conditions=conds(stack)))
    for pm in PUT_RE.finditer(s):
        if pm.group(1) in vars_:
            results.append(dict(file=path, line=line_of[a], method=method, var=pm.group(1), field='<put:' + pm.group(2) + '>',
                                op='put', statement=text, conditions=conds(stack)))
    if NEW_RE.search(s):
        results.append(dict(file=path, line=line_of[a + len(seg) - len(seg.lstrip())], method=method, var='new ' + SOBJ, field='<constructor>',
                            op='new', statement=text, conditions=conds(stack)))

def main():
    out = []
    for d in ('classes', 'triggers'):
        base = os.path.join(ROOT, d)
        for f in sorted(os.listdir(base)):
            if not (f.endswith('.cls') or f.endswith('.trigger')):
                continue
            try:
                out.extend(analyse(os.path.join(base, f)))
            except Exception as e:  # report, don't hide
                print('PARSE-FAIL', f, e, file=sys.stderr)
    for r in out:
        r['file'] = os.path.relpath(r['file'], ROOT)
    json.dump(out, open(OUT, 'w'), indent=1)
    print(len(out), 'assignments')

main()
