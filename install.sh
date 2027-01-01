#!/usr/bin/env bash
# Link these skills into ~/.claude/skills, or take the links away again.
#   ./install.sh [NAME...]            link every skill, or only the named ones
#   ./install.sh --remove [NAME...]   remove only links that point into this folder
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
dest="$HOME/.claude/skills"
remove=""
if [[ "${1:-}" == "--remove" ]]; then remove=1; shift; fi
case "${1:-}" in -*) sed -n '2,4s/^# //p' "${BASH_SOURCE[0]}" >&2; exit 2 ;; esac

names=("$@")
if (( ${#names[@]} == 0 )); then
  for path in "$here"/skills/*/SKILL.md; do names+=("$(basename "$(dirname "$path")")"); done
fi
for name in "${names[@]}"; do
  [[ "$name" != */* && -f "$here/skills/$name/SKILL.md" ]] || { echo "There is no skill called $name here." >&2; exit 2; }
done

failed=0
for name in "${names[@]}"; do
  link="$dest/$name" source="$here/skills/$name"
  if [[ -L "$link" && "$(readlink "$link")" == "$source" ]]; then
    if [[ -n "$remove" ]]; then rm "${link:?}"; echo "removed $name"; else echo "already linked: $name"; fi
  elif [[ -n "$remove" ]]; then
    echo "not linked from here: $name"
  elif [[ -e "$link" || -L "$link" ]]; then
    echo "kept yours: $link is something else, so $name was not linked" >&2
    failed=1
  else
    mkdir -p "$dest"
    ln -s "$source" "$link"
    echo "linked $name"
  fi
done
exit "$failed"
