import PolicySpec.Theorems
import PolicySpec.Oracle
import Lean

/-!
# Axiom inventory

Print the public results for readers. Inspect every theorem in the model and oracle
separately so adding a declaration without a print command cannot evade the gate.
-/

open Lean PolicySpec

#print axioms resolveConflict_maximal
#print axioms denyOverrides_preserves_blocking
#print axioms mergeExtends_preserves_parent_deny
#print axioms multiPolicy_default_fail_closed
#print axioms multiPolicy_default_order_independent
#print axioms advisory_actions_permitted
#print axioms mostSpecificWins_respects_scope_order

run_cmd do
  let env ← getEnv
  let mut checked : Nat := 0
  for modName in [`PolicySpec.Core, `PolicySpec.Theorems, `PolicySpec.Oracle] do
    let some i := env.header.moduleNames.idxOf? modName
      | throwError "Missing module {modName}"
    for info in env.header.moduleData[i]!.constants do
      if info.isAxiom then throwError "Unexpected axiom {info.name}"
      if info.isTheorem then
        let used ← collectAxioms info.name
        for ax in used do
          unless ax == ``propext || ax == ``Quot.sound do
            throwError "{info.name} depends on forbidden axiom {ax}"
        checked := checked + 1
  if checked < 7 then throwError "Incomplete theorem inventory"
  logInfo m!"Axiom check passed for {checked} theorem declarations, including generated lemmas."
