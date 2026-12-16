import PolicySpec.Inventory

/-! Standalone entry point for reviewing the axiom inventory after a library build. -/

#print axioms PolicySpec.resolveConflict_maximal
#print axioms PolicySpec.denyOverrides_preserves_blocking
#print axioms PolicySpec.mergeExtends_preserves_parent_deny
#print axioms PolicySpec.multiPolicy_default_fail_closed
#print axioms PolicySpec.multiPolicy_default_order_independent
#print axioms PolicySpec.advisory_actions_permitted
#print axioms PolicySpec.mostSpecificWins_respects_scope_order
