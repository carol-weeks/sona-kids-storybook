# SPDX-License-Identifier: GPL-3.0-or-later
{ lib
, stdenv
, python3
, gtk3
, gobject-introspection
, wrapGAppsHook3
, at-spi2-core
, adwaita-icon-theme
, gsettings-desktop-schemas
, speechd
, espeak-ng
}:

let
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ps.pycairo ]);
in
stdenv.mkDerivation {
  pname = "sona-kids-storybook";
  version = "1.0.0";

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [ ./sona_kids_storybook ./data ./README.md ./LICENSE ];
  };

  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection ];
  buildInputs = [
    gtk3
    at-spi2-core
    adwaita-icon-theme
    gsettings-desktop-schemas
    pythonEnv
  ];

  dontBuild = true;
  dontConfigure = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out/share/sona-kids-storybook $out/bin \
             $out/share/applications $out/share/doc/sona-kids-storybook
    cp -r sona_kids_storybook $out/share/sona-kids-storybook/
    install -Dm644 data/org.sona.KidsStorybook.desktop \
      $out/share/applications/org.sona.KidsStorybook.desktop
    install -Dm644 data/org.sona.KidsStorybook.svg \
      $out/share/icons/hicolor/scalable/apps/org.sona.KidsStorybook.svg
    install -Dm644 README.md $out/share/doc/sona-kids-storybook/README.md
    install -Dm644 LICENSE $out/share/doc/sona-kids-storybook/LICENSE

    cat > $out/bin/sona-kids-storybook <<EOF
    #!${stdenv.shell}
    export PYTHONPATH=$out/share/sona-kids-storybook:\$PYTHONPATH
    exec ${pythonEnv}/bin/python3 -m sona_kids_storybook "\$@"
    EOF
    chmod +x $out/bin/sona-kids-storybook

    runHook postInstall
  '';

  # Speech tools (spd-say / espeak-ng) must be on PATH at runtime.
  preFixup = ''
    gappsWrapperArgs+=(--prefix PATH : ${lib.makeBinPath [ speechd espeak-ng ]})
  '';

  meta = with lib; {
    description = "Children's books to read and hear, with reading quizzes, for blind and sighted children";
    license = licenses.gpl3Plus;
    platforms = platforms.linux;
    mainProgram = "sona-kids-storybook";
  };
}
