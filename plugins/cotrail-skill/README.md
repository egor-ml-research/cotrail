# cotrail-skill

This listing adds **only the skill** for [cotrail](https://github.com/egor-ml-research/cotrail), a local decision memory
for Claude: what was decided, rejected or put off in earlier conversations of a project, with dates. The skill tells
Claude when to use the memory: recall earlier decisions before answering, map the project with `overview` in a new
chat, save a chat on request, and what to put into subagent briefs.

**The memory server installs separately.** This plugin contains no MCP server, no hooks and no scripts, and it sends
nothing anywhere. Without the server Claude has no memory tools; the skill then shows you how to install cotrail and
never installs anything itself. Two ways:

- Claude Code plugin with the server and hooks (needs [uv](https://docs.astral.sh/uv/)):
  `/plugin marketplace add egor-ml-research/cotrail`, then `/plugin install cotrail@cotrail`.
- Or tell your agent: `install cotrail: github.com/egor-ml-research/cotrail` (it follows
  [INSTALL_FOR_AI.md](https://github.com/egor-ml-research/cotrail/blob/main/INSTALL_FOR_AI.md) and asks before
  importing anything).

## Privacy

- This skill stores nothing and sends nothing: it is text that tells Claude when to use the memory.
- The cotrail memory server, installed separately, keeps its data only on your computer (one SQLite file per
  project in `~/.cotrail`). Nothing is sent to us or to any cloud service.
- The network is used only to install the packages (PyPI) and, if you switch team memory on, to sync with your
  team's own private git repository.

## License

Apache-2.0.
