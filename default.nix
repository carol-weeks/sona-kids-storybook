# SPDX-License-Identifier: GPL-3.0-or-later
# Build with:  nix-build        Install with:  nix-env -if .
{ pkgs ? import <nixpkgs> { } }:
pkgs.callPackage ./package.nix { }
