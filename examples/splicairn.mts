/** Trusted local Node applications only. One Python process per operation. */
import { execFile } from "node:child_process";
import { isAbsolute } from "node:path";
import { promisify } from "node:util";

const run = promisify(execFile);

export type Packet = {
  text: string;
  tokens: number;
  abstained: boolean;
  ids: number[];
};

type Settings = {
  python: string;
  root: string;
  session: string;
  lexical?: boolean;
};

export function project({ python, root, session, lexical = false }: Settings) {
  if (!isAbsolute(root) || !isAbsolute(python) || !session.trim()) {
    throw new Error("Provide absolute paths and a session name.");
  }
  const args = ["-P", "-m", "splicairn", "--root", root, "--session=" + session];
  if (lexical) args.push("--lexical");

  async function call(command: string, values: string[]) {
    try {
      const { stdout } = await run(python, [...args, command, ...values], {
        windowsHide: true,
        encoding: "utf8",
        timeout: 120_000,
        maxBuffer: 2 * 1024 * 1024,
      });
      const item: unknown = JSON.parse(stdout);
      if (item && typeof item === "object" && !Array.isArray(item)) {
        return item as Record<string, unknown>;
      }
    } catch {
      // Child process errors can contain the full command and private input.
      throw new Error("Splicairn call failed. Check status and history before retrying.");
    }
    throw new Error("Expected a JSON object from Splicairn.");
  }

  return {
    async context(query: string, options: { scope?: string; budget?: number; strict?: boolean } = {}): Promise<Packet> {
      const budget = options.budget ?? 512;
      const flags = ["--budget=" + budget];
      if (options.scope !== undefined) flags.push("--scope=" + options.scope);
      if (options.strict) flags.push("--strict");
      const { text, tokens, abstained, ids } = await call("context", [...flags, "--", query]);
      if (typeof text !== "string" || typeof tokens !== "number" ||
          !Number.isInteger(tokens) || tokens < 0 || tokens > budget ||
          typeof abstained !== "boolean" || !Array.isArray(ids) ||
          !ids.every(Number.isSafeInteger)) {
        throw new Error("Invalid context packet.");
      }
      return { text, tokens, abstained, ids };
    },

    async checkpoint(completed: string, pending: string): Promise<number> {
      const { id } = await call("checkpoint", ["--", completed, pending]);
      if (typeof id !== "number" || !Number.isSafeInteger(id)) {
        throw new Error("Check history before retrying this checkpoint.");
      }
      return id;
    },
  };
}
