// Virtual Matter switch "VARMBLIXT Rainbow" for Apple Home.
// On  -> starts xyloop.py (Mac-driven smooth rainbow on the lamp)
// Off -> stops it (lamp stays at its current color)
//
//   node rainbow-switch.mjs            # first run prints a pairing code for the Home app
//
// Extra args after the script are passed to xyloop.py, e.g. `node rainbow-switch.mjs --period 40`.
// The pairing passcode is generated on first run and kept in switch.config.json (git-ignored).

import "@matter/nodejs";
import { ServerNode, Endpoint, VendorId } from "@matter/main";
import { OnOffPlugInUnitDevice } from "@matter/main/devices/on-off-plug-in-unit";
import { spawn } from "node:child_process";
import { randomInt } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CONFIG = join(HERE, "switch.config.json");
const loopArgs = process.argv.slice(2);

// Passcodes the Matter spec forbids.
const INVALID = new Set([0, 11111111, 22222222, 33333333, 44444444, 55555555,
    66666666, 77777777, 88888888, 99999999, 12345678, 87654321]);

function loadConfig() {
    if (existsSync(CONFIG)) return JSON.parse(readFileSync(CONFIG, "utf8"));
    let passcode;
    do passcode = randomInt(1, 99999999); while (INVALID.has(passcode));
    const cfg = { passcode, discriminator: randomInt(0, 4096) };
    writeFileSync(CONFIG, JSON.stringify(cfg, null, 2) + "\n", { mode: 0o600 });
    return cfg;
}

const { passcode, discriminator } = loadConfig();

const node = await ServerNode.create({
    id: "varmblixt-rainbow",
    network: { port: 5550 }, // 5540 is used by the matter.js controller that talks to the lamp
    commissioning: { passcode, discriminator },
    productDescription: { name: "VARMBLIXT Rainbow", deviceType: OnOffPlugInUnitDevice.deviceType },
    basicInformation: {
        vendorName: "varmblixt",
        vendorId: VendorId(0xfff1),
        productName: "Rainbow Switch",
        productId: 0x8000,
        nodeLabel: "VARMBLIXT Rainbow",
        serialNumber: "varm-rainbow-1",
    },
});

const sw = new Endpoint(OnOffPlugInUnitDevice, { id: "rainbow" });
await node.add(sw);

let child = null;
let wantOn = false; // what Home last asked for
let stopping = false; // we sent SIGINT and are waiting for xyloop to exit

function spawnLoop() {
    console.log("Rainbow ON");
    // detached: own process group, so a terminal Ctrl+C reaches only us and we stop it once, cleanly.
    child = spawn("python3", [join(HERE, "xyloop.py"), ...loopArgs], { cwd: HERE, stdio: "inherit", detached: true });
    child.on("exit", code => {
        const wasStopping = stopping;
        child = null;
        stopping = false;
        console.log(`xyloop exited (${code})`);
        if (wantOn && wasStopping) {
            spawnLoop(); // switched back On while the old loop was shutting down
        } else if (wantOn) {
            // The loop died on its own: show Off in Home instead of a switch that does nothing.
            wantOn = false;
            sw.set({ onOff: { onOff: false } }).catch(() => {});
        }
    });
}

function startLoop() {
    wantOn = true;
    if (!child) spawnLoop(); // if a child is still stopping, its exit handler restarts it
}

function stopLoop() {
    wantOn = false;
    if (!child || stopping) return;
    console.log("Rainbow OFF");
    stopping = true;
    child.kill("SIGINT"); // xyloop.py closes its matter.js session on SIGINT
}

sw.events.onOff.onOff$Changed.on(on => (on ? startLoop() : stopLoop()));

await node.start();
// Always start Off: the loop isn't running yet.
await sw.set({ onOff: { onOff: false } });

if (!node.lifecycle.isCommissioned) {
    const { manualPairingCode, qrPairingCode } = node.state.commissioning.pairingCodes;
    console.log(`\nAdd to Apple Home with code: ${manualPairingCode}\nQR payload: ${qrPairingCode}\n`);
} else {
    console.log("Already paired with Apple Home. Waiting for commands...");
}

let shuttingDown = false;
async function shutdown() {
    if (shuttingDown) return;
    shuttingDown = true;
    const c = child;
    stopLoop();
    if (c) {
        // Wait for xyloop to clean up; force it after 20 s.
        await new Promise(resolve => {
            const t = setTimeout(() => { c.kill("SIGKILL"); resolve(); }, 20_000);
            c.once("exit", () => { clearTimeout(t); resolve(); });
        });
    }
    await node.close();
    process.exit(0);
}
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
