import PolicySpec.Core
import Lean.Data.Json

/-!
# Batch interface

Read a JSON array from standard input. Each policy has a scope, fallback action, and rules.
Parents, when present, are already expanded. Invalid input rejects the entire batch.
-/

open Lean PolicySpec

namespace Oracle

private def keys (j : Json) (required : List String) (optional : List String := []) :
    Except String Unit := do
  let obj ← j.getObj?
  for key in required do
    unless obj.contains key do throw s!"missing field '{key}'"
  for (key, _) in obj do
    unless required.contains key || optional.contains key do
      throw s!"unknown field '{key}'"

private def field (j : Json) (key : String) : Except String String := do
  let value ← j.getObjValAs? String key
  if value.isEmpty then throw s!"empty field '{key}'"
  return value

private def strategy : String → Except String Strategy
  | "deny_overrides" => .ok .denyOverrides
  | "allow_overrides" => .ok .allowOverrides
  | "priority_first_match" => .ok .priorityFirstMatch
  | "most_specific_wins" => .ok .mostSpecificWins
  | value => .error s!"unknown strategy '{value}'"

private def scope : String → Except String Scope
  | "global" => .ok .global
  | "tenant" => .ok .tenant
  | "organization" => .ok .organization
  | "agent" => .ok .agent
  | value => .error s!"unknown scope '{value}'"

private def action : String → Except String Action
  | "allow" => .ok .allow
  | "deny" => .ok .deny
  | "warn" => .ok .warn
  | "require_approval" => .ok .requireApproval
  | "log" => .ok .log
  | value => .error s!"unknown action '{value}'"

private def actionName : Action → String
  | .allow => "allow"
  | .deny => "deny"
  | .warn => "warn"
  | .requireApproval => "require_approval"
  | .log => "log"

private def rule (s : Scope) (j : Json) : Except String Rule := do
  keys j ["name", "action", "priority", "when_type"]
  return {
    name := ← field j "name"
    action := ← action (← field j "action")
    priority := ← j.getObjValAs? Int "priority"
    whenType := ← j.getObjValAs? (Option String) "when_type"
    scope := s
  }

private def policy (j : Json) (allowParents : Bool) : Except String Policy := do
  keys j ["scope", "default_action", "rules"] (if allowParents then ["parents"] else [])
  let s ← scope (← field j "scope")
  let rs ← j.getObjValAs? (List Json) "rules"
  let fallback ← action (← field j "default_action")
  unless fallback = .allow || fallback = .deny do throw "invalid policy default"
  return { rules := ← rs.mapM (rule s), defaultAction := fallback }

private def expanded (j : Json) : Except String Policy := do
  let child ← policy j true
  if (← j.getObj?).contains "parents" then
    let parents ← j.getObjValAs? (List Json) "parents"
    return mergeExtends (← parents.mapM (policy · false)) child
  return child

private def evaluate (j : Json) : Except String Json := do
  keys j ["id", "strategy", "request", "policies"]
  let id ← field j "id"
  let s ← strategy (← field j "strategy")
  let req ← field j "request"
  let ps ← j.getObjValAs? (List Json) "policies"
  let v := evalMultiPolicy s req (← ps.mapM expanded)
  return Json.mkObj [
    ("id", toJson id), ("action", toJson (actionName v.action)),
    ("allowed", toJson v.allowed), ("matched_rule", toJson v.matchedRule)]

/-- Evaluate the whole batch before producing any output. -/
def batch (input : String) : Except String Json := do
  let rows ← (← Json.parse input).getArr?
  if rows.isEmpty then throw "empty batch"
  let ids ← rows.mapM (field · "id")
  unless ids.toList.Nodup do throw "duplicate case id"
  return .arr (← rows.mapM evaluate)

end Oracle

/-- Read the batch on stdin. Exit with status 2 on parse or validation errors. -/
def main : IO UInt32 := do
  match Oracle.batch (← (← IO.getStdin).readToEnd) with
  | .ok result => IO.println result.compress; return 0
  | .error message => IO.eprintln s!"policy-oracle: {message}"; return 2
