#!/usr/bin/env python3
"""Poste sur Discord un résumé des ajouts d'un push (cartes, scripts, images).

Entrées :
  - changes.txt : sortie de `git diff --name-status BEFORE AFTER`
  - variables d'environnement : WEBHOOK (obligatoire), BEFORE (conseillée),
    plus GITHUB_REPOSITORY / GITHUB_SHA / GITHUB_ACTOR / GITHUB_REF_NAME
    (fournies automatiquement par GitHub Actions).

Sans dépendance externe : uniquement la bibliothèque standard.
"""

import glob
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from urllib.parse import quote

WEBHOOK = os.environ.get("WEBHOOK", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "LeMeubleRandom/EdoRandomCustom")
SHA = os.environ.get("GITHUB_SHA", "HEAD")
BEFORE = os.environ.get("BEFORE", "")
ACTOR = os.environ.get("GITHUB_ACTOR", "")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")

MAX_IMAGES = 4        # images affichées dans le message (Discord : 10 embeds max)
MAX_LINES = 10        # lignes listées par section avant « et N autres »
MAX_COMMITS = 5

LUA_RE = re.compile(r"^script/(?:.+/)?c(\d+)\.lua$")
PIC_RE = re.compile(r"^pics/(\d+)\.(?:jpe?g|png)$", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# Lecture des données
# --------------------------------------------------------------------------- #

def read_changes(path="changes.txt"):
    """Retourne une liste de (statut, chemin). Pour un renommage, le nouveau chemin."""
    changes = []
    if not os.path.exists(path):
        return changes
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 2:
                continue
            changes.append((parts[0][0], parts[-1]))
    return changes


def load_card_names():
    """Construit {id: nom} à partir de tous les .cdb à la racine du dépôt."""
    names = {}
    for cdb in glob.glob("*.cdb"):
        try:
            con = sqlite3.connect(cdb)
            for card_id, name in con.execute("SELECT id, name FROM texts"):
                names[int(card_id)] = name
            con.close()
        except sqlite3.Error as e:
            print(f"Lecture de {cdb} impossible : {e}", file=sys.stderr)
    return names


def commit_lines():
    """Derniers commits du push, au format « abc1234 message »."""
    if BEFORE and set(BEFORE) != {"0"}:
        cmd = ["git", "log", f"{BEFORE}..{SHA}", "--pretty=%h %s", f"-n{MAX_COMMITS}"]
    else:
        cmd = ["git", "log", "--pretty=%h %s", "-n1", SHA]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [l for l in out.splitlines() if l.strip()]


# --------------------------------------------------------------------------- #
# URLs
# --------------------------------------------------------------------------- #

def raw_url(path):
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{quote(path)}"


def blob_url(path):
    return f"https://github.com/{REPO}/blob/{SHA}/{quote(path)}"


def overview_url():
    if BEFORE and set(BEFORE) != {"0"}:
        return f"https://github.com/{REPO}/compare/{BEFORE[:12]}...{SHA[:12]}"
    return f"https://github.com/{REPO}/commit/{SHA}"


# --------------------------------------------------------------------------- #
# Construction du message
# --------------------------------------------------------------------------- #

def limited(lines, limit=MAX_LINES):
    if len(lines) <= limit:
        return lines
    return lines[:limit] + [f"… et {len(lines) - limit} autre(s)"]


def build_embeds(changes, names):
    new_cards, edited_cards, new_pics = {}, {}, {}

    for status, path in changes:
        m = LUA_RE.match(path)
        if m:
            card_id = int(m.group(1))
            if status == "A":
                new_cards[card_id] = path
            elif status in ("M", "R"):
                edited_cards[card_id] = path
            continue
        m = PIC_RE.match(path)
        if m and status in ("A", "R"):
            new_pics[int(m.group(1))] = path

    sections = []

    if new_cards:
        lines = []
        for card_id, path in sorted(new_cards.items()):
            name = names.get(card_id, f"Carte {card_id}")
            line = f"• **{name}** (`{card_id}`) — [script]({blob_url(path)})"
            if card_id in new_pics:
                line += f" · [image]({raw_url(new_pics[card_id])})"
            lines.append(line)
        sections.append(f"🃏 **Nouvelles cartes ({len(new_cards)})**\n" + "\n".join(limited(lines)))

    if edited_cards:
        lines = [
            f"• {names.get(cid, cid)} (`{cid}`) — [script]({blob_url(p)})"
            for cid, p in sorted(edited_cards.items())
        ]
        sections.append(f"✏️ **Scripts modifiés ({len(edited_cards)})**\n" + "\n".join(limited(lines)))

    if new_pics:
        header = f"🖼️ **Nouvelles illustrations ({len(new_pics)})**"

        # Les images rattachées à une nouvelle carte ont déjà leur lien
        # dans la section « Nouvelles cartes » : on ne liste que les autres.
        other_pics = {i: p for i, p in new_pics.items() if i not in new_cards}
        if other_pics:
            lines = []
            for pic_id, path in sorted(other_pics.items()):
                name = names.get(pic_id)
                label = f"**{name}** (`{pic_id}`)" if name else f"`{pic_id}`"
                lines.append(f"• {label} — [voir l'image]({raw_url(path)})")
            header += "\n" + "\n".join(limited(lines))

        sections.append(header)

    commits = commit_lines()
    if commits:
        sections.append("📝 **Commits**\n" + "\n".join(f"• `{c.split(' ', 1)[0]}` {c.split(' ', 1)[-1]}" for c in commits))

    if not sections:
        sections.append("Aucun ajout de carte ou d'illustration détecté dans ce push.")

    # Images à afficher : d'abord celles des nouvelles cartes, puis les autres
    ordered_ids = [i for i in sorted(new_cards) if i in new_pics]
    ordered_ids += [i for i in sorted(new_pics) if i not in new_cards]
    shown = ordered_ids[:MAX_IMAGES]

    url = overview_url()
    main = {
        "title": f"Nouveautés sur {BRANCH}",
        "url": url,
        "description": "\n\n".join(sections)[:4000],
        "color": 0x5865F2,
    }
    if ACTOR:
        main["footer"] = {"text": f"par {ACTOR}"}

    embeds = [main]
    if shown:
        main["image"] = {"url": raw_url(new_pics[shown[0]])}
        # Même `url` que l'embed principal → Discord les regroupe en galerie
        for pic_id in shown[1:]:
            embeds.append({"url": url, "image": {"url": raw_url(new_pics[pic_id])}})

    return embeds


# --------------------------------------------------------------------------- #
# Envoi
# --------------------------------------------------------------------------- #

def send(embeds):
    payload = json.dumps({"username": "LeMeubleRobotisé", "embeds": embeds[:10]}).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK,
        data=payload,
        headers={
            "Content-Type": "application/json",
            # Discord refuse parfois le User-Agent par défaut de urllib
            "User-Agent": "EdoRandomCustom-notifier (GitHub Actions)",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"Discord a répondu {resp.status}")
    except urllib.error.HTTPError as e:
        print(f"Erreur Discord {e.code} : {e.read().decode('utf-8', 'replace')}", file=sys.stderr)
        sys.exit(1)


def main():
    if not WEBHOOK:
        print("Variable WEBHOOK vide : secret DISCORD_WEBHOOK_URL manquant ?", file=sys.stderr)
        sys.exit(1)
    changes = read_changes()
    embeds = build_embeds(changes, load_card_names())
    send(embeds)


if __name__ == "__main__":
    main()
