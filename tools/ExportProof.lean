import Lean

open Lean

private def fail (message : String) : IO α := throw (IO.userError message)

private def kind (info : ConstantInfo) : String :=
  match info with
  | .thmInfo _ => "theorem"
  | .defnInfo _ => "definition"
  | .opaqueInfo _ => "opaque"
  | .axiomInfo _ => "axiom"
  | _ => "other"

private def definingModule (env : Environment) (name : Name) : String :=
  match env.getModuleIdxFor? name with
  | some i => env.header.moduleNames[i.toNat]!.toString
  | none => "?"

private partial def collect (expr : Expr) (acc : Std.HashSet Name) : Std.HashSet Name :=
  match expr with
  | .const n _ => acc.insert n
  | .proj n _ e => collect e (acc.insert n)
  | .app f a => collect a (collect f acc)
  | .lam _ t b _ | .forallE _ t b _ => collect b (collect t acc)
  | .letE _ t v b _ => collect b (collect v (collect t acc))
  | .mdata _ e => collect e acc
  | _ => acc

private def references (expr : Expr) : Array String :=
  ((collect expr {}).toArray.map Name.toString).qsort (· < ·)

unsafe def main (args : List String) : IO Unit := do
  let (mode, moduleText, declarationText) ← match args with
    | [mode, mod, decl] => pure (mode, mod, decl)
    | _ => fail "Usage: lean --run ExportProof.lean (inspect|export) MODULE DECLARATION"
  unless mode == "inspect" || mode == "export" do fail "Expected inspect or export."
  let mod := moduleText.toName
  let decl := declarationText.toName
  initSearchPath (← findSysroot)
  let modulePath ← findOLean mod
  if mode == "export" then enableInitializersExecution
  let env ← importModules #[{ module := mod }] {} 0 (loadExts := mode == "export")
  let some info := env.find? decl | fail s!"Declaration not found: {decl}"
  let body := info.value? (allowOpaque := true)
  let common : List (String × Json) := [
    ("schema", toJson (1 : Nat)), ("module", toJson moduleText),
    ("olean", toJson modulePath.toString), ("definedIn", toJson (definingModule env decl)),
    ("declaration", toJson declarationText), ("kind", toJson (kind info)),
    ("hasBody", toJson body.isSome),
    ("universeParameters", toJson (info.levelParams.map Name.toString)),
    ("typeConstants", toJson (references info.type)),
    ("bodyConstants", toJson (body.map references |>.getD #[]))]
  if mode == "inspect" then
    IO.println (Json.mkObj common).compress
  else
    let some value := body | fail s!"No retained body for {decl}. Do not replace it with an axiom."
    let pp := ({} : Options).setBool `pp.proofs true |>.setBool `pp.universes true
      |>.setBool `pp.explicit true |>.setBool `pp.fullNames true |>.setBool `pp.notation false
      |>.setBool `pp.deepTerms true |>.setBool `pp.letVarTypes true |>.set `pp.maxSteps (1000000 : Nat)
    let type ← PrettyPrinter.ppExprLegacy env {} {} pp info.type
    let term ← PrettyPrinter.ppExprLegacy env {} {} pp value
    IO.println (Json.mkObj (common ++ [("type", toJson type.pretty), ("body", toJson term.pretty)])).compress
