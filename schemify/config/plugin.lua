---@type schemify.Plugin
return {
  name = "cktimg",
  module = "pyshim.wasm",
  prefix = "cktimg",
  child = { "python3", "src/plugin.py" },
  grants = { "spawn:python3", "read_project", "write_project" },
}
