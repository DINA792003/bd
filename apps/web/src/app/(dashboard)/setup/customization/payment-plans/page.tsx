"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowDown, ArrowLeft, ArrowUp, Plus, Star, Trash2 } from "lucide-react";
import {
  PAYMENT_PLAN_MAX_MILESTONES,
  isPaymentPlanTotalExact,
  paymentPlanTotal,
  quotationScheduleAmounts,
  validatePaymentPlan,
} from "@dct-crm/shared";
import { paymentPlanApi } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useToast } from "@/hooks/use-toast";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

interface Milestone {
  key: string;
  name: string;
  percentage: string;
  dueDays: string;
  description: string;
  raiseDemandEnabled: boolean;
}

interface PlanRecord {
  id: string;
  name: string;
  description?: string | null;
  isActive: boolean;
  isDefault: boolean;
  availableInQuotations: boolean;
  quotationCount?: number;
  milestones: Array<{ name: string; percentage: number; dueDays: number; description?: string | null; raiseDemandEnabled?: boolean }>;
}

interface PlanDraft {
  id?: string;
  name: string;
  description: string;
  isActive: boolean;
  isDefault: boolean;
  availableInQuotations: boolean;
  milestones: Milestone[];
}

const SAMPLE_AMOUNT = 5000000;
const formatInr = (amount: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(amount);

let milestoneCounter = 0;
const newMilestone = (partial: Partial<Milestone> = {}): Milestone => ({
  key: `m${++milestoneCounter}`,
  name: "",
  percentage: "",
  dueDays: "0",
  description: "",
  raiseDemandEnabled: false,
  ...partial,
});

const emptyDraft = (): PlanDraft => ({
  name: "",
  description: "",
  isActive: false,
  isDefault: false,
  availableInQuotations: true,
  milestones: [newMilestone()],
});

const draftFromPlan = (plan: PlanRecord): PlanDraft => ({
  id: plan.id,
  name: plan.name,
  description: plan.description ?? "",
  isActive: plan.isActive,
  isDefault: plan.isDefault,
  availableInQuotations: plan.availableInQuotations,
  milestones: plan.milestones.map((milestone) => newMilestone({
    name: milestone.name,
    percentage: String(milestone.percentage),
    dueDays: String(milestone.dueDays),
    description: milestone.description ?? "",
    raiseDemandEnabled: milestone.raiseDemandEnabled === true,
  })),
});

const toPayload = (draft: PlanDraft) => ({
  name: draft.name.trim(),
  description: draft.description.trim() || null,
  isActive: draft.isActive,
  isDefault: draft.isDefault,
  availableInQuotations: draft.availableInQuotations,
  milestones: draft.milestones.map((milestone) => ({
    name: milestone.name.trim(),
    percentage: milestone.percentage.trim() === "" ? Number.NaN : Number(milestone.percentage),
    dueDays: milestone.dueDays.trim() === "" ? Number.NaN : Number(milestone.dueDays),
    description: milestone.description.trim() || null,
    raiseDemandEnabled: milestone.raiseDemandEnabled,
  })),
});

function PlanPreview({ milestones }: { milestones: Array<{ name: string; percentage: number }> }) {
  const valid = milestones.filter((milestone) => Number.isFinite(milestone.percentage));
  const amounts = quotationScheduleAmounts(SAMPLE_AMOUNT, valid.map((milestone) => milestone.percentage));
  const total = paymentPlanTotal(valid);
  return (
    <div className="rounded-lg border bg-slate-50 p-3 text-sm">
      <p className="mb-2 text-xs font-medium text-slate-500">Preview on {formatInr(SAMPLE_AMOUNT)}</p>
      <ul className="space-y-1">
        {valid.map((milestone, index) => (
          <li key={index} className="flex justify-between gap-4">
            <span>{milestone.name || `Milestone ${index + 1}`} · {milestone.percentage}%</span>
            <span className="font-medium">{formatInr(amounts[index])}</span>
          </li>
        ))}
      </ul>
      <div className={`mt-2 flex justify-between border-t pt-2 font-semibold ${isPaymentPlanTotalExact(valid) ? "text-emerald-700" : "text-rose-600"}`}>
        <span>Total · {total}%</span>
        <span>{formatInr(amounts.reduce((sum, amount) => sum + amount, 0))}</span>
      </div>
    </div>
  );
}

export default function PaymentPlansPage() {
  const { toast } = useToast();
  const { isAdmin, isSuperAdmin } = useAuth();
  const [plans, setPlans] = React.useState<PlanRecord[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [draft, setDraft] = React.useState<PlanDraft | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [formError, setFormError] = React.useState("");

  const load = React.useCallback(async () => {
    try {
      setLoading(true);
      const response = await paymentPlanApi.list();
      setPlans(Array.isArray(response.data.data) ? response.data.data : []);
    } catch (error: any) {
      toast({ title: "Unable to load payment plans", description: error?.response?.data?.error || "Try again.", variant: "destructive" as any });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  React.useEffect(() => { void load(); }, [load]);

  const updateMilestone = (key: string, patch: Partial<Milestone>) =>
    setDraft((current) => current && ({
      ...current,
      milestones: current.milestones.map((milestone) => milestone.key === key ? { ...milestone, ...patch } : milestone),
    }));

  const moveMilestone = (index: number, direction: -1 | 1) =>
    setDraft((current) => {
      if (!current) return current;
      const target = index + direction;
      if (target < 0 || target >= current.milestones.length) return current;
      const milestones = [...current.milestones];
      [milestones[index], milestones[target]] = [milestones[target], milestones[index]];
      return { ...current, milestones };
    });

  const save = async () => {
    if (!draft) return;
    const payload = toPayload(draft);
    const errors = validatePaymentPlan(payload);
    if (errors.length > 0) {
      setFormError(errors[0]);
      return;
    }
    try {
      setSaving(true);
      setFormError("");
      if (draft.id) await paymentPlanApi.update(draft.id, payload);
      else await paymentPlanApi.create(payload);
      toast({ title: draft.id ? "Payment plan updated" : "Payment plan created" });
      setDraft(null);
      await load();
    } catch (error: any) {
      setFormError(error?.response?.data?.error || "Unable to save the payment plan.");
    } finally {
      setSaving(false);
    }
  };

  const saveFlags = async (plan: PlanRecord, patch: Partial<Pick<PlanRecord, "isActive" | "isDefault" | "availableInQuotations">>) => {
    const next = { ...plan, ...patch };
    if (!next.isActive || !next.availableInQuotations) next.isDefault = false;
    try {
      await paymentPlanApi.update(plan.id, {
        name: next.name,
        description: next.description ?? null,
        isActive: next.isActive,
        isDefault: next.isDefault,
        availableInQuotations: next.availableInQuotations,
        milestones: next.milestones.map(({ name, percentage, dueDays, description, raiseDemandEnabled }) => ({ name, percentage, dueDays, description: description ?? null, raiseDemandEnabled: raiseDemandEnabled === true })),
      });
      await load();
    } catch (error: any) {
      toast({ title: "Unable to update plan", description: error?.response?.data?.error || "Try again.", variant: "destructive" as any });
    }
  };

  const remove = async (plan: PlanRecord) => {
    if (!window.confirm(`Delete payment plan "${plan.name}"?`)) return;
    try {
      await paymentPlanApi.remove(plan.id);
      toast({ title: "Payment plan deleted" });
      await load();
    } catch (error: any) {
      toast({ title: "Unable to delete plan", description: error?.response?.data?.error || "Try again.", variant: "destructive" as any });
    }
  };

  if (!isAdmin && !isSuperAdmin) {
    return <p className="p-6 text-sm text-slate-600">Administrator access is required to manage payment plans.</p>;
  }

  const draftPayload = draft ? toPayload(draft) : null;

  return (
    <div className="space-y-6">
      <div className="border-b border-sky-100 pb-6">
        <Link href="/setup" className="inline-flex items-center gap-2 text-sm text-[#1479a8] hover:text-blue-600">
          <ArrowLeft className="h-4 w-4" /> Back to Setup
        </Link>
        <div className="mt-5 flex items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[#075d91]">Payment Plans</h1>
            <p className="mt-2 max-w-2xl text-[#1479a8]">Configure the payment plans offered in the Quotation Builder. Each plan's milestones must total exactly 100% before it can be activated.</p>
          </div>
          <Button onClick={() => { setFormError(""); setDraft(emptyDraft()); }}><Plus className="mr-2 h-4 w-4" />New plan</Button>
        </div>
      </div>

      {loading ? <p className="text-sm text-slate-500">Loading payment plans...</p> : plans.length === 0 ? (
        <div className="rounded-xl border border-dashed p-8 text-center text-sm text-slate-500">
          No payment plans yet. Create one to make it available in the Quotation Builder.
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {plans.map((plan) => (
            <div key={plan.id} className="space-y-3 rounded-xl border bg-white p-4 shadow-sm">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="font-semibold text-slate-900">{plan.name}</h2>
                  {plan.description && <p className="mt-1 text-xs text-slate-500">{plan.description}</p>}
                </div>
                <div className="flex shrink-0 gap-1">
                  {plan.isDefault && <Badge>Default</Badge>}
                  <Badge variant={plan.isActive ? "secondary" : "outline"}>{plan.isActive ? "Active" : "Inactive"}</Badge>
                </div>
              </div>
              <PlanPreview milestones={plan.milestones} />
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
                <label className="flex items-center gap-2">
                  <Switch checked={plan.isActive} onCheckedChange={(checked) => void saveFlags(plan, { isActive: checked })} aria-label={`Activate ${plan.name}`} />
                  Active
                </label>
                <label className="flex items-center gap-2">
                  <Switch checked={plan.availableInQuotations} onCheckedChange={(checked) => void saveFlags(plan, { availableInQuotations: checked })} aria-label={`Offer ${plan.name} in quotations`} />
                  In quotations
                </label>
                <div className="ml-auto flex gap-2">
                  {!plan.isDefault && plan.isActive && plan.availableInQuotations && (
                    <Button size="sm" variant="outline" onClick={() => void saveFlags(plan, { isDefault: true })}><Star className="mr-1 h-3 w-3" />Make default</Button>
                  )}
                  <Button size="sm" variant="outline" onClick={() => { setFormError(""); setDraft(draftFromPlan(plan)); }}>Edit</Button>
                  <Button size="sm" variant="outline" onClick={() => void remove(plan)} aria-label={`Delete ${plan.name}`}><Trash2 className="h-4 w-4" /></Button>
                </div>
              </div>
              {(plan.quotationCount ?? 0) > 0 && <p className="text-xs text-slate-500">Used by {plan.quotationCount} quotation{plan.quotationCount === 1 ? "" : "s"}; those keep their original plan details.</p>}
            </div>
          ))}
        </div>
      )}

      <Dialog open={Boolean(draft)} onOpenChange={(open) => { if (!open) setDraft(null); }}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          <DialogHeader><DialogTitle>{draft?.id ? "Edit payment plan" : "New payment plan"}</DialogTitle></DialogHeader>
          {draft && draftPayload && (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="plan-name">Plan name *</Label>
                  <Input id="plan-name" value={draft.name} maxLength={120} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="plan-description">Description</Label>
                  <Input id="plan-description" value={draft.description} maxLength={500} onChange={(event) => setDraft({ ...draft, description: event.target.value })} />
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>Milestones</Label>
                  <Button type="button" size="sm" variant="outline" disabled={draft.milestones.length >= PAYMENT_PLAN_MAX_MILESTONES} onClick={() => setDraft({ ...draft, milestones: [...draft.milestones, newMilestone()] })}>
                    <Plus className="mr-1 h-3 w-3" />Add milestone
                  </Button>
                </div>
                {draft.milestones.map((milestone, index) => (
                  <div key={milestone.key} className="grid gap-2 rounded-lg border p-2 sm:grid-cols-[1fr_90px_90px_auto]">
                    <Input aria-label={`Milestone ${index + 1} name`} placeholder="Milestone name" value={milestone.name} maxLength={120} onChange={(event) => updateMilestone(milestone.key, { name: event.target.value })} />
                    <Input aria-label={`Milestone ${index + 1} percentage`} placeholder="%" inputMode="decimal" value={milestone.percentage} onChange={(event) => updateMilestone(milestone.key, { percentage: event.target.value })} />
                    <Input aria-label={`Milestone ${index + 1} due days`} placeholder="Due days" inputMode="numeric" value={milestone.dueDays} onChange={(event) => updateMilestone(milestone.key, { dueDays: event.target.value })} />
                    <div className="flex gap-1">
                      <Button type="button" size="icon" variant="ghost" aria-label="Move up" disabled={index === 0} onClick={() => moveMilestone(index, -1)}><ArrowUp className="h-4 w-4" /></Button>
                      <Button type="button" size="icon" variant="ghost" aria-label="Move down" disabled={index === draft.milestones.length - 1} onClick={() => moveMilestone(index, 1)}><ArrowDown className="h-4 w-4" /></Button>
                      <Button type="button" size="icon" variant="ghost" aria-label="Remove milestone" disabled={draft.milestones.length === 1} onClick={() => setDraft({ ...draft, milestones: draft.milestones.filter((item) => item.key !== milestone.key) })}><Trash2 className="h-4 w-4" /></Button>
                    </div>
                    <Textarea className="min-h-[40px] sm:col-span-4" aria-label={`Milestone ${index + 1} condition`} placeholder="Payment description or condition (optional)" maxLength={300} value={milestone.description} onChange={(event) => updateMilestone(milestone.key, { description: event.target.value })} />
                    <label className="flex items-center gap-2 text-sm sm:col-span-4">
                      <Switch checked={milestone.raiseDemandEnabled} onCheckedChange={(checked) => updateMilestone(milestone.key, { raiseDemandEnabled: checked })} aria-label={`Enable Raise Demand for milestone ${index + 1}`} />
                      Enable Raise Demand
                    </label>
                  </div>
                ))}
              </div>

              <PlanPreview milestones={draftPayload.milestones} />

              <div className="flex flex-wrap gap-6 text-sm">
                <label className="flex items-center gap-2"><Switch checked={draft.isActive} onCheckedChange={(checked) => setDraft({ ...draft, isActive: checked, isDefault: checked ? draft.isDefault : false })} />Active</label>
                <label className="flex items-center gap-2"><Switch checked={draft.availableInQuotations} onCheckedChange={(checked) => setDraft({ ...draft, availableInQuotations: checked, isDefault: checked ? draft.isDefault : false })} />Available in quotations</label>
                <label className="flex items-center gap-2"><Switch checked={draft.isDefault} disabled={!draft.isActive || !draft.availableInQuotations} onCheckedChange={(checked) => setDraft({ ...draft, isDefault: checked })} />Default plan</label>
              </div>
              {formError && <p role="alert" className="text-sm text-rose-600">{formError}</p>}
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDraft(null)}>Cancel</Button>
            <Button disabled={saving} onClick={() => void save()}>{saving ? "Saving..." : "Save plan"}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
