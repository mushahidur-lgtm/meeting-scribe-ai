// Runs before Playwright starts any server: gives each run a fresh database and storage directory.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const store = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "backend", "storage-e2e");
fs.rmSync(store, { recursive: true, force: true });
fs.mkdirSync(store, { recursive: true });
