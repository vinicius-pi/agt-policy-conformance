import PolicySpec.Core

/-!
# Properties of the reference evaluator

The claims concern the definitions in Core. They do not assume that another evaluator
implements those definitions or that a particular YAML document was parsed correctly.
-/

namespace PolicySpec

/-- A nonempty candidate set yields a member whose rank dominates every other member. -/
theorem resolveConflict_maximal (s : Strategy) {rs : List Rule} {r : Rule} (hr : r ∈ rs) :
    ∃ w ∈ rs, resolveConflict s rs = some w ∧ ∀ x ∈ rs, s.rank x ≤ s.rank w := by
  let ordered := rs.mergeSort (fun x y ↦ decide (y.priority ≤ x.priority))
  have mem (x : Rule) : x ∈ ordered ↔ x ∈ rs := List.mem_mergeSort
  have hn := List.ne_nil_of_mem ((mem r).mpr hr)
  refine ⟨ordered.maxOn s.rank hn, (mem _).mp List.maxOn_mem, ?_, ?_⟩
  · exact List.maxOn?_eq_some_maxOn hn
  · intro x hx
    exact List.le_apply_maxOn_of_mem ((mem x).mpr hx)

/-- A blocking candidate forces a blocking winner, regardless of its priority or position. -/
theorem denyOverrides_preserves_blocking {rs : List Rule} {r : Rule} (hr : r ∈ rs)
    (hb : r.action.isPermitted = false) :
    ∃ w ∈ rs, resolveConflict .denyOverrides rs = some w ∧ w.action.isPermitted = false := by
  obtain ⟨w, hw, hwin, hmax⟩ := resolveConflict_maximal .denyOverrides hr
  refine ⟨w, hw, hwin, ?_⟩
  have h := hmax r hr
  cases ha : w.action.isPermitted with
  | false => rfl
  | true => simp [Strategy.rank, hb, ha] at h

/-- A matching parent denial survives additive merging and blocks the merged policy. -/
theorem mergeExtends_preserves_parent_deny {ps : List Policy} {p : Policy} {r : Rule}
    (child : Policy) (req : String) (hp : p ∈ ps) (hr : r ∈ p.matching req)
    (hd : r.action = .deny) :
    r ∈ (mergeExtends ps child).matching req ∧
      (evalMultiPolicy .denyOverrides req [mergeExtends ps child]).allowed = false := by
  have hs : r ∈ (mergeExtends ps child).matching req := by
    obtain ⟨hmem, htest⟩ := List.mem_filter.mp hr
    exact List.mem_filter.mpr
      ⟨List.mem_append_left _ (List.mem_flatMap.mpr ⟨p, hp, hmem⟩), htest⟩
  obtain ⟨w, _, hw, hblock⟩ := denyOverrides_preserves_blocking hs (by rw [hd]; rfl)
  refine ⟨hs, ?_⟩
  simpa only [evalMultiPolicy, List.flatMap_cons, List.flatMap_nil, List.append_nil, hw,
    Verdict.allowed] using hblock

/-- With no matches, any explicit default denial forces a denial. -/
theorem multiPolicy_default_fail_closed (s : Strategy) (req : String) {ps : List Policy}
    (hn : ps.flatMap (Policy.matching req) = []) {p : Policy} (hp : p ∈ ps)
    (hd : p.defaultAction = .deny) :
    evalMultiPolicy s req ps = { action := .deny } := by
  have h : ps.all (fun q ↦ decide (q.defaultAction = .allow)) = false := by
    apply Bool.eq_false_iff.mpr
    intro hall
    have ha := of_decide_eq_true (List.all_eq_true.mp hall p hp)
    rw [hd] at ha
    contradiction
  simp [evalMultiPolicy, hn, resolveConflict, defaultVerdict, h]

/-- Every reordering preserves the whole default verdict, including the empty policy list. -/
theorem multiPolicy_default_order_independent (s : Strategy) (req : String) {ps qs : List Policy}
    (perm : ps.Perm qs) (hn : ps.flatMap (Policy.matching req) = []) :
    evalMultiPolicy s req ps = evalMultiPolicy s req qs := by
  have hn' : qs.flatMap (Policy.matching req) = [] :=
    ((perm.symm.flatMap_right (Policy.matching req)).trans (by rw [hn])).eq_nil
  have hall (f : Policy → Bool) : ps.all f = qs.all f := by
    apply Bool.eq_iff_iff.mpr
    simp only [List.all_eq_true, perm.mem_iff]
  simp only [evalMultiPolicy, hn, hn', defaultVerdict, perm.isEmpty_eq, hall]

/-- Both advisory actions permit the request. -/
theorem advisory_actions_permitted :
    Action.warn.isPermitted = true ∧ Action.log.isPermitted = true := ⟨rfl, rfl⟩

/-- Specificity strictly orders the four scopes and outranks every priority. -/
theorem mostSpecificWins_respects_scope_order {rs : List Rule} {r : Rule} (hr : r ∈ rs) :
    Scope.global.rank < Scope.tenant.rank ∧ Scope.tenant.rank < Scope.organization.rank ∧
      Scope.organization.rank < Scope.agent.rank ∧
      ∃ w ∈ rs, resolveConflict .mostSpecificWins rs = some w ∧
        ∀ x ∈ rs, x.scope.rank ≤ w.scope.rank :=
  ⟨by decide, by decide, by decide, resolveConflict_maximal .mostSpecificWins hr⟩

end PolicySpec
