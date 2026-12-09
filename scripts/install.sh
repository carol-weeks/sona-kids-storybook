#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Install Sona Kids Education 2 into your Nix user profile and run a quick check.
set -euo pipefail
cd "$(dirname "$0")/.."

if command -v nix >/dev/null 2>&1 && nix flake --help >/dev/null 2>&1 \
   && [ -d .git ] && git ls-files --error-unmatch flake.nix >/dev/null 2>&1; then
  nix profile install .
else
  nix-env -if default.nix
fi

echo
echo "Installed. Start it from your application menu (Sona Kids Education 2)"
echo "or run:  sona-kids-education-2"
echo
echo "NixOS tip: for built-in speech enable speech-dispatcher with"
echo "  services.speechd.enable = true;"
echo "in your configuration.nix (screen reader users already have it)."
