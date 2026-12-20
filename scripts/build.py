#!/usr/bin/env python3
"""
LE PRÉCIS — DSCG UE 4 « Comptabilité et audit » (programme session 2027).

Construit public/index.html à partir de :
  - data/programme.json          (nœuds du programme officiel : colonne vertébrale du site)
  - content/fiches/*.md          (une fiche = un fichier Markdown avec front matter)
  - templates/index_template.html (marqueur __BUNDLE_JSON__)

Appelé par GitHub Actions à chaque push ; lançable à la main : python3 scripts/build.py

Deux niveaux de messages (repris de l'UE 1) :
  « ⚠ Validation »              incohérence de structure -> publication interrompue
  « ℹ ... lien(s) non résolu(s) » renvois facultatifs -> sans effet bloquant
"""
import glob
import html as ihtml
import json
import os
import re
import datetime
import unicodedata

VERSION = "ue4-v1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAMME = os.path.join(ROOT, "data", "programme.json")
FICHES_DIR = os.path.join(ROOT, "content", "fiches")
TEMPLATE = os.path.join(ROOT, "templates", "index_template.html")
OUT_DIR = os.path.join(ROOT, "public")
OUT = os.path.join(OUT_DIR, "index.html")

TYPES = ["notion", "methode", "traitement", "comparatif", "norme",
         "procedure-audit", "cas-pratique", "synthese"]
STATUTS = ["brouillon", "a-verifier", "valide"]
PERIMETRES = ["programme", "limite", "exclu", "prerequis"]
REFERENTIELS = ["FR", "IFRS", "commun"]


# ---------------------------------------------------------------- Markdown
def inline(text):
    t = ihtml.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?![\*\w])", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|#/[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t


def num(s):
    s = s.strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "").replace(",", ".")
    if s == "":
        return 0.0
    return float(s)


def render_ecriture(rows, caption, fid, errs):
    body, td, tc, ok = [], 0.0, 0.0, True
    for r in rows:
        cells = [c.strip() for c in r.split("|")]
        while len(cells) < 4:
            cells.append("")
        compte, libelle, deb, cre = cells[:4]
        try:
            td += num(deb)
            tc += num(cre)
        except ValueError:
            ok = False  # montants non numériques (gabarit) : pas de contrôle d'équilibre
        cls = "cr" if (deb == "" and cre != "") else ""
        body.append(f'<tr class="{cls}"><td class="c">{inline(compte)}</td>'
                    f'<td>{inline(libelle)}</td><td class="n">{inline(deb)}</td>'
                    f'<td class="n">{inline(cre)}</td></tr>')
    if ok and abs(td - tc) > 0.005:
        errs.append(f"Écriture déséquilibrée dans la fiche « {fid} » "
                    f"({caption or 'sans titre'}) : débit {td:g} ≠ crédit {tc:g}")
    cap = f"<caption>{inline(caption)}</caption>" if caption else ""
    return ('<div class="table-wrap"><table class="ecr">' + cap +
            "<thead><tr><th>Compte</th><th>Libellé</th><th>Débit</th><th>Crédit</th></tr></thead><tbody>" +
            "".join(body) + "</tbody></table></div>")


def md_to_html(body, fid="", errs=None):
    errs = errs if errs is not None else []
    lines = body.split("\n")
    out, i, n = [], 0, len(lines)
    para, list_kind = [], None

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    def close_list():
        nonlocal list_kind
        if list_kind:
            out.append(f"</{list_kind}>")
            list_kind = None

    while i < n:
        line = lines[i].strip()
        if not line:
            flush_para(); close_list(); i += 1; continue
        if line.startswith(":::"):
            flush_para(); close_list()
            name = line[3:].strip()
            i += 1
            inner = []
            while i < n and lines[i].strip() != ":::":
                inner.append(lines[i]); i += 1
            i += 1
            if name == "table":
                rows = [[c.strip() for c in r.split("|")] for r in inner if r.strip()]
                if rows:
                    head = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
                    bd = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
                    out.append(f'<div class="table-wrap"><table class="cmp"><thead><tr>{head}</tr></thead><tbody>{bd}</tbody></table></div>')
            elif name == "ecriture":
                cap, rows = "", []
                for r in inner:
                    if r.strip().startswith("@"):
                        cap = r.strip()[1:].strip()
                    elif r.strip():
                        rows.append(r)
                out.append(render_ecriture(rows, cap, fid, errs))
            elif name == "comparatif":
                rows = [[c.strip() for c in r.split("|")] for r in inner if r.strip()]
                bd = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in (r + ["", "", ""])[:3]) + "</tr>" for r in rows)
                out.append('<div class="table-wrap"><table class="cmp fr-ifrs"><thead><tr><th>Point</th>'
                           '<th>Référentiel français</th><th>IFRS</th></tr></thead><tbody>' + bd + "</tbody></table></div>")
            elif name in ("regle", "pedago", "exemple"):
                label = {"regle": "📜 Règle officielle", "pedago": "🎓 Explication pédagogique",
                         "exemple": "🧪 Exemple fictif"}[name]
                out.append(f'<aside class="blk {name}"><div class="blk-h">{label}</div>' +
                           md_to_html("\n".join(inner), fid, errs) + "</aside>")
            else:
                errs.append(f"Bloc inconnu « :::{name} » dans la fiche « {fid} »")
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", line)
        if m:
            flush_para(); close_list()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1; continue
        if line == "---":
            flush_para(); close_list(); out.append("<hr>"); i += 1; continue
        m = re.match(r"^([-*]|\d+\.)\s+(.*)$", line)
        if m:
            flush_para()
            kind = "ol" if m.group(1)[0].isdigit() else "ul"
            if list_kind != kind:
                close_list(); out.append(f"<{kind}>"); list_kind = kind
            out.append(f"<li>{inline(m.group(2))}</li>")
            i += 1; continue
        if line.startswith(">"):
            flush_para(); close_list()
            out.append("<blockquote>" + inline(line.lstrip("> ")) + "</blockquote>")
            i += 1; continue
        close_list()
        para.append(line)
        i += 1
    flush_para(); close_list()
    return "\n".join(out)


def parse_fiche(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n\n?(.*)$", text, re.S)
    if not m:
        raise ValueError("front matter absent ou mal formé")
    meta = {}
    for line in m.group(1).split("\n"):
        if ": " not in line:
            continue
        k, v = line.split(": ", 1)
        try:
            meta[k.strip()] = json.loads(v)
        except Exception:
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def norm(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


def strip_tags(h):
    return ihtml.unescape(re.sub(r"<[^>]+>", " ", h))


# ---------------------------------------------------------------- Build
def main():
    errs, infos = [], []
    prog = json.load(open(PROGRAMME, encoding="utf-8"))

    # --- programme
    nodes, seen = {}, set()
    for b in prog["blocs"]:
        for nd in b["noeuds"]:
            if nd["id"] in seen:
                errs.append(f"Nœud du programme en double : {nd['id']}")
            seen.add(nd["id"])
            nd["bloc"] = b["id"]
            nodes[nd["id"]] = nd
    if sum(b["heures"] for b in prog["blocs"]) != sum(prog["heures_parties"].values()):
        errs.append("Programme : le total des heures des blocs diffère du total des parties")

    # --- fiches
    fiches, ids = [], set()
    for path in sorted(glob.glob(os.path.join(FICHES_DIR, "*.md"))):
        name = os.path.basename(path)
        try:
            meta, body = parse_fiche(path)
        except Exception as e:
            errs.append(f"Fiche illisible « {name} » : {e}")
            continue
        fid = meta.get("id", "")
        if not fid:
            errs.append(f"Fiche sans « id » : {name}"); continue
        if fid in ids:
            errs.append(f"Identifiant de fiche en double : {fid}"); continue
        ids.add(fid)
        for k in ("titre", "type", "noeuds", "statut"):
            if k not in meta:
                errs.append(f"Fiche « {fid} » : champ obligatoire « {k} » manquant")
        if meta.get("type") not in TYPES:
            errs.append(f"Fiche « {fid} » : type inconnu « {meta.get('type')} » (attendu : {', '.join(TYPES)})")
        if meta.get("statut") not in STATUTS:
            errs.append(f"Fiche « {fid} » : statut inconnu « {meta.get('statut')} » (attendu : {', '.join(STATUTS)})")
        if meta.get("perimetre", "programme") not in PERIMETRES:
            errs.append(f"Fiche « {fid} » : périmètre inconnu « {meta.get('perimetre')} »")
        if meta.get("referentiel", "commun") not in REFERENTIELS:
            errs.append(f"Fiche « {fid} » : référentiel inconnu « {meta.get('referentiel')} »")
        nds = meta.get("noeuds", [])
        if not isinstance(nds, list):
            errs.append(f"Fiche « {fid} » : « noeuds » doit être une liste"); nds = []
        for nid in nds:
            if nid not in nodes:
                errs.append(f"Fiche « {fid} » : nœud du programme inexistant « {nid} »")
        h = md_to_html(body, fid, errs)
        fiches.append({
            "id": fid, "titre": meta.get("titre", fid), "type": meta.get("type", ""),
            "noeuds": nds, "referentiel": meta.get("referentiel", "commun"),
            "perimetre": meta.get("perimetre", "programme"), "statut": meta.get("statut", "brouillon"),
            "alias": meta.get("alias", []), "voir_aussi": meta.get("voir_aussi", []),
            "resume": meta.get("resume", ""), "html": h,
        })

    # --- renvois facultatifs + rétroliens
    by_id = {f["id"]: f for f in fiches}
    unresolved = 0
    for f in fiches:
        f["cite_par"] = []
    for f in fiches:
        for t in f["voir_aussi"]:
            if t in by_id:
                by_id[t]["cite_par"].append(f["id"])
            else:
                unresolved += 1
                infos.append(f"  - {f['id']} -> {t}")

    # --- index de recherche (sans accents, insensible à la casse)
    search = []
    for b in prog["blocs"]:
        for nd in b["noeuds"]:
            x = " ".join([nd["titre"]] + nd.get("savoirs", []) + nd.get("inclus", []) +
                         nd.get("exclus", []) + [nd.get("note", "")])
            search.append({"k": "noeud", "id": nd["id"], "t": norm(nd["titre"]), "a": "", "x": norm(x)})
    for f in fiches:
        search.append({"k": "fiche", "id": f["id"], "t": norm(f["titre"]),
                       "a": norm(" ".join(f["alias"])), "x": norm(f["resume"] + " " + strip_tags(f["html"]))})

    bundle = {"version": VERSION, "date": datetime.date.today().isoformat(),
              "programme": prog, "fiches": fiches, "search": search,
              "types": TYPES, "statuts": STATUTS}

    print(f"build.py {VERSION} — {len(nodes)} nœuds, {len(fiches)} fiche(s)")
    if errs:
        print("⚠ Validation")
        for e in errs:
            print("  - " + e)
        raise SystemExit(1)
    if unresolved:
        print(f"ℹ {unresolved} lien(s) non résolu(s) (renvois facultatifs, sans effet) :")
        print("\n".join(infos))

    tpl = open(TEMPLATE, encoding="utf-8").read()
    data = json.dumps(bundle, ensure_ascii=False).replace("</", "<\\/")
    os.makedirs(OUT_DIR, exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(tpl.replace("__BUNDLE_JSON__", data))
    print(f"OK -> public/index.html ({os.path.getsize(OUT)//1024} Ko)")


if __name__ == "__main__":
    main()
