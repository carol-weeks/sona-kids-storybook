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
  pname = "sona-kids-education-2";
  version = "1.0.0";

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [ ./sona_kids_education_2 ./data ./README.md ./LICENSE ];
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

    mkdir -p $out/share/sona-kids-education-2 $out/bin \
             $out/share/applications $out/share/doc/sona-kids-education-2
    cp -r sona_kids_education_2 $out/share/sona-kids-education-2/
    install -Dm644 data/org.sona.KidsEducation2.desktop \
      $out/share/applications/org.sona.KidsEducation2.desktop
    install -Dm644 data/org.sona.KidsEducation2.svg \
      $out/share/icons/hicolor/scalable/apps/org.sona.KidsEducation2.svg
    install -Dm644 README.md $out/share/doc/sona-kids-education-2/README.md
    install -Dm644 LICENSE $out/share/doc/sona-kids-education-2/LICENSE

    cat > $out/bin/sona-kids-education-2 <<EOF
    #!${stdenv.shell}
    export PYTHONPATH=$out/share/sona-kids-education-2:\$PYTHONPATH
    exec ${pythonEnv}/bin/python3 -m sona_kids_education_2 "\$@"
    EOF
    chmod +x $out/bin/sona-kids-education-2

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
    mainProgram = "sona-kids-education-2";
  };
}
