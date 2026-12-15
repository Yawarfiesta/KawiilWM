{ lib, pkgs, ... }:
let
  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
  previewSources = pkgs.runCommand "chaacux-preview-sources" { } ''
    mkdir -p "$out/components"
    cp -r ${../../components/diagnostics} "$out/components/diagnostics"
    cp -r ${../../components/tzolkin} "$out/components/tzolkin"
  '';
  previewPython = pkgs.runCommand "chaacux-preview-python" {
    nativeBuildInputs = [ pkgs.makeWrapper ];
  } ''
    makeWrapper ${python}/bin/python3 "$out/bin/python3" \
      --prefix GI_TYPELIB_PATH : ${lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [
        pkgs.glib pkgs.gobject-introspection pkgs.gtk3 pkgs.gtk-layer-shell pkgs.gdk-pixbuf pkgs.pango
        pkgs.harfbuzz pkgs.at-spi2-core
      ])} \
      --set CHAACUX_ROOT ${previewSources}
  '';
  terminalConfig = pkgs.writeText "chaacux-terminal.kdl" (lib.replaceStrings
    [ ''spawn "ghostty"'' ]
    [ ''spawn "env" "LIBGL_ALWAYS_SOFTWARE=1" "ghostty"'' ]
    (builtins.readFile ../../prototypes/niri-reference/config/niri/terminal.kdl));
  baseWaybarConfig = lib.mapAttrsRecursive (
    _: value:
    if builtins.isString value then
      lib.replaceStrings
        [ "/usr/bin/python3" "CHAACUX_POWER_ACTIONS=live" "\${CHAACUX_ROOT:-$HOME/Projects/chaacux}" ]
        [ "${previewPython}/bin/python3" "CHAACUX_POWER_ACTIONS=preview" "${previewSources}" ]
        value
    else
      value
  ) (builtins.fromJSON (builtins.readFile ../../prototypes/niri-reference/waybar.json));
  # Waybar 0.15 renders ChaacUX's inline glyph marker as text.
  calendarText = lib.escapeShellArg '' .text |= (split("\\n") | last) '';
  waybarConfig = lib.recursiveUpdate baseWaybarConfig {
    "custom/tzolkin".exec = "${baseWaybarConfig."custom/tzolkin".exec} | ${lib.getExe pkgs.jq} -c ${calendarText}";
  };
in
{
  programs.niri.enable = true;
  services.displayManager.gdm.enable = true;
  services.desktopManager.gnome.enable = true;
  hardware.graphics.enable = true;
  security.pam.services.swaylock = { };
  services.pipewire = {
    enable = true;
    pulse.enable = true;
  };
  environment.systemPackages = with pkgs; [
    waybar ghostty fuzzel swaylock pavucontrol playerctl brightnessctl
  ];

  environment.etc = {
    "niri".source = pkgs.runCommand "chaacux-niri-config" { } ''
      mkdir -p "$out/config/niri"
      cp ${../../prototypes/niri-reference/config.kdl} "$out/config.kdl"
      cp ${terminalConfig} "$out/config/niri/terminal.kdl"
    '';
    "xdg/waybar".source = pkgs.runCommand "chaacux-waybar-config" { } ''
      mkdir -p "$out"
      cp ${pkgs.writeText "chaacux-waybar.json" (builtins.toJSON waybarConfig)} "$out/config"
      cp ${../../config/waybar/style.css} "$out/style.css"
      cp ${../../config/waybar/palette.css} "$out/palette.css"
      cp ${../../config/waybar/strip-shadow-left.svg} "$out/strip-shadow-left.svg"
      cp ${../../config/waybar/strip-shadow-right.svg} "$out/strip-shadow-right.svg"
    '';
  };
}
