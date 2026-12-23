#!/usr/bin/env python3
"""Poste sur Discord un résumé des ajouts d'un push (cartes, scripts, images).

Entrées :
  - changes.txt : sortie de `git diff --name-status BEFORE AFTER`
  - variables d'environnement : WEBHOOK (obligatoire), BEFORE (conseillée),
    PING (optionnelle, ex. "<@&123456789012345678>"),
    plus GITHUB_REPOSITORY / GITHUB_SHA / GITHUB_ACTOR / GITHUB_REF_NAME
    (fournies automatiquement par GitHub Actions).

Sans dépendance externe : uniquement la bibliothèque standard.
"""

import glob
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import quote

WEBHOOK = os.environ.get("WEBHOOK", "")
WEBHOOK_2 = os.environ.get("WEBHOOK_2", "")     # second salon (optionnel)
REPO = os.environ.get("GITHUB_REPOSITORY", "LeMeubleRandom/EdoRandomCustom")
SHA = os.environ.get("GITHUB_SHA", "HEAD")
BEFORE = os.environ.get("BEFORE", "")
ACTOR = os.environ.get("GITHUB_ACTOR", "")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
PING = "" #os.environ.get("PING", "")
PING_2 = ""

MAX_IMAGES = 3              # images par message (galerie)
MAX_IMAGE_MESSAGES = 10      # nombre max de messages d'images (10 × 3 = 30 images)
MAX_LINES = 25              # lignes listées par section avant « et N autres »
MAX_DESC = 3800             # taille max d'une description (limite Discord : 4096)
MAX_MESSAGES = 10           # nombre max de messages de texte (les galeries sont comptées à part)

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
    """Construit {id: nom} à partir de tous les .cdb du dépôt, sous-dossiers compris."""
    names = {}

    # Les bases les plus profondes sont lues d'abord, celles de la racine en dernier :
    # en cas d'ID en double, tes cartes perso (à la racine) gardent la priorité.
    cdbs = sorted(
        glob.glob("**/*.cdb", recursive=True),
        key=lambda p: (-p.count(os.sep), p),
    )

    for cdb in cdbs:
        try:
            con = sqlite3.connect(cdb)
            for card_id, name in con.execute("SELECT id, name FROM texts"):
                names[int(card_id)] = name
            con.close()
        except sqlite3.Error as e:
            print(f"Lecture de {cdb} impossible : {e}", file=sys.stderr)
    return names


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


def chunk_text(text, limit=MAX_DESC):
    """Coupe le texte en morceaux ≤ limit, uniquement entre deux lignes."""
    chunks, current = [], ""
    for line in text.split("\n"):
        if len(line) > limit:
            line = line[: limit - 1] + "…"
        if current and len(current) + len(line) + 1 > limit:
            chunks.append(current.strip("\n"))
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current.strip("\n"):
        chunks.append(current.strip("\n"))
    return chunks


def build_embeds(changes, names):
    """Retourne une liste de messages ; chaque message est une liste d'embeds."""
    new_cards, edited_cards, new_pics = {}, {}, {}
    updated_ids = set()     # images remplacées sous le même nom (statut M)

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
        if m and status in ("A", "R", "M"):
            pic_id = int(m.group(1))
            new_pics[pic_id] = path
            if status == "M":
                updated_ids.add(pic_id)

    # Verrou : pas de message sans nouveau script ni illustration ajoutée/remplacée
    if not new_cards and not new_pics:
        return []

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
        if updated_ids:
            header = f"🖼️ **Illustrations ({len(new_pics)})** · 🔄 = image remplacée"
        else:
            header = f"🖼️ **Nouvelles illustrations ({len(new_pics)})**"

        # Les images rattachées à une nouvelle carte ont déjà leur lien
        # dans la section « Nouvelles cartes » : on ne liste que les autres.
        other_pics = {i: p for i, p in new_pics.items() if i not in new_cards}
        if other_pics:
            lines = []
            for pic_id, path in sorted(other_pics.items()):
                name = names.get(pic_id)
                label = f"**{name}** (`{pic_id}`)" if name else f"`{pic_id}`"
                mark = "🔄 " if pic_id in updated_ids else ""
                lines.append(f"• {mark}{label} — [voir l'image]({raw_url(path)})")
            header += "\n" + "\n".join(limited(lines))

        sections.append(header)

    # Images à afficher : d'abord celles des nouvelles cartes, puis les autres
    ordered_ids = [i for i in sorted(new_cards) if i in new_pics]
    ordered_ids += [i for i in sorted(new_pics) if i not in new_cards]
    shown = ordered_ids[:MAX_IMAGES * MAX_IMAGE_MESSAGES]
    batches = [shown[i:i + MAX_IMAGES] for i in range(0, len(shown), MAX_IMAGES)]

    url = overview_url()
    chunks = chunk_text("\n\n".join(sections))

    if len(chunks) > MAX_MESSAGES:
        chunks = chunks[:MAX_MESSAGES]
        chunks[-1] += "\n\n… liste tronquée, voir le lien du titre pour le détail complet."

    total = len(chunks)
    suffix = f" (1/{total})" if total > 1 else ""

    main = {
        "title": f"Nouveautés sur {BRANCH}{suffix}",
        "url": url,
        "description": chunks[0],
        "color": 0x5865F2,
    }
    if ACTOR:
        main["footer"] = {"text": f"par {ACTOR}"}

    first = [main]
    if batches:
        main["image"] = {"url": raw_url(new_pics[batches[0][0]])}
        # Même `url` que l'embed principal → Discord les regroupe en galerie
        for pic_id in batches[0][1:]:
            first.append({"url": url, "image": {"url": raw_url(new_pics[pic_id])}})

    messages = [first]
    for n, chunk in enumerate(chunks[1:], start=2):
        messages.append([{
            "title": f"Nouveautés sur {BRANCH} ({n}/{total})",
            "url": url,
            "description": chunk,
            "color": 0x5865F2,
        }])

    # Un message de galerie par lot d'images supplémentaire
    for batch in batches[1:]:
        messages.append([
            {"url": url, "image": {"url": raw_url(new_pics[pic_id])}}
            for pic_id in batch
        ])

    return messages


# --------------------------------------------------------------------------- #
# Envoi
# --------------------------------------------------------------------------- #

def post(webhook, embeds, content=""):
    """Envoie un message. Retourne True en cas de succès, False sinon."""
    body = {"username": "LeMeubleRobotisé", "embeds": embeds[:10]}
    if content:
        body["content"] = content
    payload = json.dumps(body).encode("utf-8")

    for attempt in range(3):
        req = urllib.request.Request(
            webhook,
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
                return True
        except urllib.error.HTTPError as e:
            err = e.read().decode("utf-8", "replace")
            if e.code == 429 and attempt < 2:   # trop de requêtes : on attend, puis on réessaie
                try:
                    wait = float(json.loads(err).get("retry_after", 2))
                except (ValueError, TypeError):
                    wait = 2
                time.sleep(wait + 0.5)
                continue
            print(f"Erreur Discord {e.code} : {err}", file=sys.stderr)
            return False
    return False


def main():
    if not WEBHOOK:
        print("Variable WEBHOOK vide : secret DISCORD_WEBHOOK_URL manquant ?", file=sys.stderr)
        sys.exit(1)
    messages = build_embeds(read_changes(), load_card_names())
    if not messages:
        print("Aucun nouveau script ni nouvelle illustration : pas de message envoyé.")
        return
    # (webhook, ping) pour chaque salon configuré
    targets = [(WEBHOOK, PING)]
    if WEBHOOK_2:
        targets.append((WEBHOOK_2, PING_2))

    failed = False
    for n, (webhook, ping) in enumerate(targets, start=1):
        print(f"Envoi vers le webhook {n}")
        for i, embeds in enumerate(messages):
            # Le ping n'est envoyé que sur le premier message
            if not post(webhook, embeds, content=ping if i == 0 else ""):
                failed = True
                break      # on abandonne ce salon, mais on tente quand même le suivant
            time.sleep(1)  # évite de saturer le webhook entre deux messages

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()