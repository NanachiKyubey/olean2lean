import Lean

open Lean

partial def exprSize : Expr → Nat
  | .bvar _ => 1
  | .fvar _ => 1
  | .mvar _ => 1
  | .sort _ => 1
  | .const _ _ => 1
  | .lit _ => 1
  | .app f a => 1 + exprSize f + exprSize a
  | .lam _ t b _ => 1 + exprSize t + exprSize b
  | .forallE _ t b _ => 1 + exprSize t + exprSize b
  | .letE _ t v b _ => 1 + exprSize t + exprSize v + exprSize b
  | .mdata _ e => exprSize e
  | .proj _ _ e => 1 + exprSize e

partial def exprConsts (e : Expr) (acc : Array Name) : Array Name :=
  match e with
  | .bvar _ | .fvar _ | .mvar _ | .sort _ | .lit _ => acc
  | .const n _ => if acc.contains n then acc else acc.push n
  | .app f a => exprConsts a (exprConsts f acc)
  | .lam _ t b _ => exprConsts b (exprConsts t acc)
  | .forallE _ t b _ => exprConsts b (exprConsts t acc)
  | .letE _ t v b _ => exprConsts b (exprConsts v (exprConsts t acc))
  | .mdata _ e => exprConsts e acc
  | .proj _ _ e => exprConsts e acc

def modOf (env : Environment) (c : Name) : String :=
  match env.getModuleIdxFor? c with
  | some i => (env.header.moduleNames[i.toNat]!).toString
  | none => "?"

def jsonEscape (s : String) : String :=
  s.foldl (fun acc c => acc ++ (match c with
    | '"' => "\\\""
    | '\\' => "\\\\"
    | '\n' => "\\n"
    | _ => c.toString)) ""

def main (args : List String) : IO Unit := do
  -- usage: read_expr <Module> [limit] [out.json] [--all]
  let mod := args.head!.toName
  let limit := match args with | _ :: n :: _ => n.toNat! | _ => 15
  let outFile := match args with | _ :: _ :: f :: _ => some f | _ => none
  let all := args.contains "--all"
  let env ← importModules #[({ module := mod } : Import)] {} 0
  let modName := mod.toString
  let mut infos : Array (Name × ConstantInfo) := #[]
  for (n, ci) in env.constants.toList do
    if (`_private).isPrefixOf n then pure () else
    if all || (modOf env n == modName) then infos := infos.push (n, ci)
  let sorted := infos.qsort (fun a b =>
    exprSize (a.2.value?.getD (.bvar 0)) > exprSize (b.2.value?.getD (.bvar 0)))
  IO.println s!"module {mod}: {infos.size} declarations (own module only; use --all for the whole environment)"
  let mut rows : Array String := #[]
  let mut shown := 0
  for (n, ci) in sorted do
    if shown >= limit then break
    let kind := match ci with
      | .axiomInfo _ => "axiom" | .thmInfo _ => "theorem" | .defnInfo _ => "def"
      | .opaqueInfo _ => "opaque" | .quotInfo _ => "quot" | .inductInfo _ => "induct"
      | .ctorInfo _ => "ctor" | .recInfo _ => "rec"
    let v : Option Expr := match ci with
      | .defnInfo dv => dv.value
      | .thmInfo tv => some tv.value
      | .opaqueInfo ov => some ov.value
      | _ => none
    let vsize := v.map exprSize |>.getD 0
    let cs := v.map (fun e => exprConsts e #[]) |>.getD #[]
    let mut byMod : Std.HashMap String Nat := {}
    for c in cs do
      let m := modOf env c
      byMod := byMod.insert m ((byMod.getD m 0) + 1)
    let strs := (byMod.toList.map (fun p => s!"{p.1}:{p.2}")).toArray.qsort (· < ·)
    let byModStr := String.intercalate ", " strs.toList
    IO.println s!"{n}  [{kind}]  type={exprSize ci.type} nodes  proof={vsize} nodes  consts={cs.size}"
    IO.println s!"    consts by module: {byModStr}"
    rows := rows.push ("{\"name\":\"" ++ n.toString ++ "\",\"kind\":\"" ++ kind ++ "\",\"typeNodes\":" ++ toString (exprSize ci.type) ++ ",\"proofNodes\":" ++ toString vsize ++ ",\"consts\":" ++ toString cs.size ++ ",\"constsByModule\":\"" ++ jsonEscape byModStr ++ "\"}")
    shown := shown + 1
  match outFile with
  | some f => IO.FS.writeFile f ("[\n" ++ String.intercalate ",\n" rows.toList ++ "\n]\n")
  | none => pure ()
