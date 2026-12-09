# SPDX-License-Identifier: GPL-3.0-or-later
{
  description = "Sona Kids Storybook - children's books and reading quizzes for blind and sighted readers";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAll (pkgs: rec {
        sona-kids-storybook = pkgs.callPackage ./package.nix { };
        default = sona-kids-storybook;
      });

      apps = forAll (pkgs: rec {
        sona-kids-storybook = {
          type = "app";
          program = "${self.packages.${pkgs.system}.default}/bin/sona-kids-storybook";
        };
        default = sona-kids-storybook;
      });

      devShells = forAll (pkgs: {
        default = pkgs.mkShell {
          nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
          buildInputs = [
            pkgs.gtk3
            pkgs.at-spi2-core
            pkgs.adwaita-icon-theme
            pkgs.gsettings-desktop-schemas
            pkgs.speechd
            pkgs.espeak-ng
            pkgs.gst_all_1.gstreamer
            pkgs.gst_all_1.gst-plugins-base
            pkgs.gst_all_1.gst-plugins-good
            (pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.pycairo ]))
          ];
        };
      });

      # For NixOS users: add `sona-kids-storybook.overlays.default` or use
      # `environment.systemPackages = [ sona-kids-storybook.packages.${system}.default ];`
      overlays.default = final: prev: {
        sona-kids-storybook = final.callPackage ./package.nix { };
      };
    };
}
