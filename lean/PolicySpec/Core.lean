import Std

/-!
# A reference policy evaluator

Rules carry their effective scope. The input already selects the applicable policies.
A rule either matches every request or tests the request's action type for equality.
-/

namespace PolicySpec

/-- The five actions covered by this model. -/
inductive Action where
  | allow | deny | warn | requireApproval | log
  deriving DecidableEq, Repr

/-- Advisory actions permit the request. Approval is a separate blocking outcome. -/
def Action.isPermitted : Action → Bool
  | .allow | .warn | .log => true
  | .deny | .requireApproval => false

/-- Policy scopes, from broadest to narrowest. -/
inductive Scope where
  | global | tenant | organization | agent
  deriving DecidableEq, Repr

/-- A higher rank means a narrower scope. -/
def Scope.rank : Scope → Nat
  | .global => 0
  | .tenant => 1
  | .organization => 2
  | .agent => 3

/-- How to choose a rule when several match. -/
inductive Strategy where
  | denyOverrides | allowOverrides | priorityFirstMatch | mostSpecificWins
  deriving DecidableEq, Repr

/-- A normalized rule. Names serve as labels and need not be unique. -/
structure Rule where
  name : String
  action : Action
  scope : Scope := .global
  priority : Int := 0
  whenType : Option String := none
  deriving Repr

/-- A set of rules in declaration order and a fallback action. -/
structure Policy where
  rules : List Rule
  defaultAction : Action := .deny
  deriving Repr

/-- The winning action and the originating rule, if one matched. -/
structure Verdict where
  action : Action
  matchedRule : Option String := none
  deriving DecidableEq, Repr

/-- Derive permission from the action so the two cannot disagree. -/
def Verdict.allowed (v : Verdict) : Bool := v.action.isPermitted

/-- Each parent contributes every rule. Already expanded ancestors may occur more than once. -/
def mergeExtends (parents : List Policy) (child : Policy) : Policy :=
  { child with rules := parents.flatMap Policy.rules ++ child.rules }

/-- Select a class of candidates before breaking ties by priority and then declaration order. -/
def Strategy.rank : Strategy → Rule → Nat
  | .denyOverrides, r => if r.action.isPermitted then 0 else 1
  | .allowOverrides, r => if r.action = .allow then 1 else 0
  | .priorityFirstMatch, _ => 0
  | .mostSpecificWins, r => r.scope.rank

/-- Stable priority order followed by the first maximizer of the strategy's rank. -/
def resolveConflict (strategy : Strategy) (rules : List Rule) : Option Rule :=
  (rules.mergeSort (fun x y ↦ decide (y.priority ≤ x.priority))).maxOn? strategy.rank

/-- A missing condition is unconditional. -/
def Policy.matching (request : String) (p : Policy) : List Rule :=
  p.rules.filter fun r ↦ r.whenType.all (· == request)

/-- Defaults permit a request only when at least one policy applies and all explicitly allow. -/
def defaultVerdict (policies : List Policy) : Verdict :=
  if !policies.isEmpty && policies.all (fun p ↦ decide (p.defaultAction = .allow)) then
    { action := .allow }
  else
    { action := .deny }

/-- Resolve matching rules across policies, consulting defaults only when none match. -/
def evalMultiPolicy (strategy : Strategy) (request : String) (policies : List Policy) : Verdict :=
  match resolveConflict strategy (policies.flatMap (Policy.matching request)) with
  | some r => { action := r.action, matchedRule := some r.name }
  | none => defaultVerdict policies

end PolicySpec
