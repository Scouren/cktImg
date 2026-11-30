{
  description = "cktImg: draw a SPICE netlist as a schematic from stated intent";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        cktimg = pkgs.python3Packages.buildPythonPackage {
          pname = "cktimg";
          version = "0.1.3";
          pyproject = true;
          src = ./.;
          build-system = [ pkgs.python3Packages.setuptools ];
          checkPhase = "python -W error -m unittest discover -s tests -t .";
        };
      in {
        packages.default = cktimg;
        checks.default = cktimg;
        devShells.default = pkgs.mkShell { packages = [ pkgs.python3 ]; };
      });
}
