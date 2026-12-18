#!/bin/bash
# Mac half of Job Watch: checks the boards that block GitHub's servers, then pushes data/mac.json.
cd "$(dirname "$0")" || exit 1
# launchd often starts this right after the Mac wakes, before Wi-Fi is back: wait up to 10 minutes
for i in $(seq 60); do
  /usr/bin/host -W 3 github.com >/dev/null 2>&1 && break
  [ "$i" = 60 ] && { echo "$(date '+%Y-%m-%d %H:%M') no internet after 10 minutes; skipping this run"; exit 0; }
  sleep 10
done
git pull --rebase -q
/Library/Frameworks/Python.framework/Versions/3.15/bin/python3 watch.py --mac
git add data/mac.json
git diff --cached --quiet || git commit -q -m "Mac boards $(date '+%Y-%m-%d %H:%M')"
git push -q
