import assert from "node:assert/strict";
import { project } from "./splicairn.mts";

const [python, root] = process.argv.slice(2);
const settings = { python, root, lexical: true };
const first = project({ ...settings, session: "dispatch-review" });
const packet = await first.context("retry policy", { scope: "retry policy", budget: 512 });
assert.match(packet.text, /30 second/);
assert.match(packet.text, /Never log webhook/);
const held = await first.context("retry policy price", { strict: true });
assert.equal(held.abstained, true);
const id = await first.checkpoint("Checked retry ceiling", "Review webhook diagnostics");
const second = project({ ...settings, session: "dispatch-followup" });
const recovered = await second.context("webhook diagnostics", { scope: "handoff" });
assert.ok(recovered.ids.includes(id));
assert.match(recovered.text, /Review webhook diagnostics/);
console.log("Verified the decision, strict review and cross-session checkpoint.");
