{
  description = "Clan Raid combat simulator for Overgeared Hero builds";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  outputs = { self, nixpkgs }:
    let
      forAll = f: nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ] (s: f nixpkgs.legacyPackages.${s});
    in {
      packages = forAll (pkgs: rec {
        # The React page, built with the dependencies pinned in web/package-lock.json.
        web = pkgs.buildNpmPackage {
          pname = "oh-raid-web";
          version = "0.1.0";
          src = ./web;
          npmDeps = pkgs.importNpmLock { npmRoot = ./web; };
          npmConfigHook = pkgs.importNpmLock.npmConfigHook;
          npmBuildFlags = [ "--" "--outDir" "dist" ];
          installPhase = "cp -r dist $out";
        };
        default = pkgs.python3Packages.buildPythonApplication {
          pname = "oh-raid-simulator";
          version = "0.1.0";
          pyproject = true;
          src = self;
          build-system = [ pkgs.python3Packages.setuptools ];
          dependencies = with pkgs.python3Packages; [ matplotlib fastapi uvicorn ];
          preBuild = "cp -r ${web} raid_sim/web_dist && chmod -R u+w raid_sim/web_dist";
          nativeCheckInputs = with pkgs.python3Packages; [ pytestCheckHook httpx ];
          meta.mainProgram = "oh-raid";
        };
      });
      devShells = forAll (pkgs: {
        default = pkgs.mkShell {
          inputsFrom = [ self.packages.${pkgs.stdenv.hostPlatform.system}.default ];
          packages = [ pkgs.python3Packages.pytest pkgs.python3Packages.httpx pkgs.nodejs ];
        };
      });
      # services.oh-raid-web: the web page as a systemd service.
      nixosModules.default = { config, lib, pkgs, ... }:
        let cfg = config.services.oh-raid-web; in {
          options.services.oh-raid-web = {
            enable = lib.mkEnableOption "the Clan Raid simulator web page";
            package = lib.mkOption {
              type = lib.types.package;
              default = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
            };
            host = lib.mkOption { type = lib.types.str; default = "127.0.0.1"; };
            port = lib.mkOption { type = lib.types.port; default = 8000; };
            assetsDir = lib.mkOption {
              type = lib.types.path;
              default = "/var/lib/oh-raid-web/assets";
              description = "Folder holding the unpacked Fan Kit (optional, sprites only).";
            };
          };
          config = lib.mkIf cfg.enable {
            systemd.services.oh-raid-web = {
              description = "Clan Raid simulator web page";
              wantedBy = [ "multi-user.target" ];
              after = [ "network.target" ];
              environment = {
                OH_ASSETS_DIR = toString cfg.assetsDir;
                OH_PROFILES_DIR = "${self}/profiles";
                OH_DB = "/var/lib/oh-raid-web/profiles.sqlite3";
                MPLCONFIGDIR = "/var/cache/oh-raid-web";
              };
              serviceConfig = {
                ExecStart = "${cfg.package}/bin/oh-raid-web --host ${cfg.host} --port ${toString cfg.port}";
                Restart = "on-failure";
                DynamicUser = true;
                StateDirectory = "oh-raid-web";
                CacheDirectory = "oh-raid-web";
                NoNewPrivileges = true;
                ProtectSystem = "strict";
                ProtectHome = true;
                PrivateTmp = true;
                PrivateDevices = true;
                RestrictAddressFamilies = [ "AF_INET" "AF_INET6" ];
                MemoryMax = "512M";
              };
            };
          };
        };
    };
}
