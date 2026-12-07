/**
 * VithaiGuard v0.8.8 — Managed Loopback Launcher Harness (ESM)
 *
 * Allocates a verified free nonzero loopback port on 127.0.0.1, spawns
 * `launcher/start_local.py` with supported CLI arguments (never `--no-browser`,
 * never `--port 0`), confirms live `/v1/health` readiness and profile parity,
 * captures sanitized diagnostics, and supports deterministic restart + shutdown.
 */
import { spawn } from "node:child_process";
import net from "node:net";
import path from "node:path";

/**
 * Allocates an ephemeral free nonzero TCP port on 127.0.0.1.
 * @returns {Promise<number>}
 */
export async function allocateFreePort() {
  return await new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on("error", reject);
    srv.listen(0, "127.0.0.1", () => {
      const addr = srv.address();
      if (!addr || typeof addr === "string" || addr.port <= 0) {
        srv.close(() => reject(new Error("Failed to allocate valid nonzero loopback port")));
        return;
      }
      const freePort = addr.port;
      srv.close((err) => {
        if (err) reject(err);
        else resolve(freePort);
      });
    });
  });
}

/**
 * Starts `launcher/start_local.py` on a real free nonzero loopback port and waits
 * until `/v1/health` responds 200 OK with matching `demoProfile`.
 *
 * @param {{ repoRoot: string, dataDir: string, profile: string, pythonBin?: string, startupTimeoutMs?: number }} opts
 */
export async function startManagedServer(opts) {
  const {
    repoRoot,
    dataDir,
    profile,
    pythonBin = process.env.VG_PYTHON ?? "python3",
    startupTimeoutMs = 20_000,
  } = opts;

  const port = await allocateFreePort();
  const logs = [];
  const proc = spawn(
    pythonBin,
    [
      path.join(repoRoot, "launcher", "start_local.py"),
      "--data-dir",
      dataDir,
      "--demo-profile",
      profile,
      "--port",
      String(port),
    ],
    {
      cwd: repoRoot,
      env: { ...process.env, PYTHONUNBUFFERED: "1" },
      stdio: ["ignore", "pipe", "pipe"],
    }
  );

  let baseUrl = "";
  let launcherToken = "";

  await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      reject(
        new Error(
          `Timed out waiting for managed launcher (${profile}, port=${port}). Logs:\n${logs.join("")}`
        )
      );
    }, startupTimeoutMs);

    const onChunk = (chunk) => {
      const s = chunk.toString("utf-8");
      logs.push(s);
      const urlMatch = s.match(/http:\/\/127\.0\.0\.1:(\d+)/);
      if (urlMatch && Number(urlMatch[1]) > 0) {
        baseUrl = urlMatch[0];
      }
      const tokMatch = s.match(/Launcher token\s*:\s*([A-Za-z0-9._~-]+)/i);
      if (tokMatch) {
        launcherToken = tokMatch[1];
      }
      if (baseUrl && launcherToken) {
        clearTimeout(timeout);
        resolve();
      }
    };

    proc.stdout?.on("data", onChunk);
    proc.stderr?.on("data", onChunk);
    proc.on("exit", (code) => {
      if (!baseUrl || !launcherToken) {
        clearTimeout(timeout);
        reject(new Error(`Launcher exited early (code=${code}). Logs:\n${logs.join("")}`));
      }
    });
  });

  // Confirm live /v1/health readiness and profile parity
  let initialHealth = null;
  let lastErr = null;
  for (let i = 0; i < 60; i += 1) {
    try {
      const res = await fetch(`${baseUrl}/v1/health`, { cache: "no-store" });
      if (res.ok) {
        initialHealth = await res.json();
        break;
      }
      lastErr = new Error(`/v1/health returned HTTP ${res.status}`);
    } catch (err) {
      lastErr = err;
    }
    await new Promise((r) => setTimeout(r, 150));
  }

  if (!initialHealth) {
    await stopManagedServer({ proc });
    throw new Error(
      `Managed launcher did not pass /v1/health readiness (${lastErr instanceof Error ? lastErr.message : String(lastErr)}). Logs:\n${logs.join("")}`
    );
  }
  if (initialHealth.demoProfile !== profile) {
    await stopManagedServer({ proc });
    throw new Error(
      `Managed launcher profile mismatch: expected '${profile}', got '${initialHealth.demoProfile}'`
    );
  }

  const dbPath = path.join(dataDir, "vithaiguard_synthetic.sqlite3");
  return { proc, port, baseUrl, launcherToken, dataDir, dbPath, logs, initialHealth };
}

/**
 * Stops a managed launcher process cleanly (SIGTERM with 5s SIGKILL fallback).
 * @param {{ proc: import("node:child_process").ChildProcess } | null} srv
 */
export async function stopManagedServer(srv) {
  if (!srv || !srv.proc) return;
  if (srv.proc.exitCode === null) {
    srv.proc.kill("SIGTERM");
    await new Promise((resolve) => {
      const t = setTimeout(() => {
        try {
          srv.proc.kill("SIGKILL");
        } catch {
          // ignore
        }
        resolve();
      }, 5_000);
      srv.proc.once("exit", () => {
        clearTimeout(t);
        resolve();
      });
    });
  }
}

/**
 * Redacts launcher tokens and any supplied credentials from captured logs.
 * @param {string[]} lines
 * @param {string[]} [secrets]
 * @returns {string}
 */
export function sanitizeLogs(lines, secrets = []) {
  let out = lines.join("").replace(/Launcher token\s*:\s*[A-Za-z0-9._~-]+/gi, "Launcher token : [REDACTED]");
  for (const secret of secrets) {
    if (secret && secret.length > 0) {
      out = out.split(secret).join("[REDACTED_CREDENTIAL]");
    }
  }
  return out;
}
