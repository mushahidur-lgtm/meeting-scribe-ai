import fs from "node:fs";
import path from "node:path";

/** Controlled fixtures only. No real recordings are ever used. */
export default async function globalSetup() {
  const fx = path.join(__dirname, ".fixtures");
  fs.mkdirSync(fx, { recursive: true });
  fs.writeFileSync(path.join(fx, "standup.wav"), wav(2));
  fs.writeFileSync(path.join(fx, "fake-video.mp4"), Buffer.from("this is definitely not an mp4 file at all"));
  fs.writeFileSync(path.join(fx, "malware.exe"), Buffer.concat([Buffer.from("MZ"), Buffer.alloc(200)]));
  fs.writeFileSync(path.join(fx, "corrupt.wav"), Buffer.concat([Buffer.from("RIFF\x24\x00\x00\x00WAVE"), Buffer.alloc(300)]));
}

function wav(seconds: number): Buffer {
  const rate = 16000, n = rate * seconds, data = Buffer.alloc(n * 2);
  for (let i = 0; i < n; i++) data.writeInt16LE(Math.round(8000 * Math.sin(i / 20)), i * 2);
  const h = Buffer.alloc(44);
  h.write("RIFF", 0); h.writeUInt32LE(36 + data.length, 4); h.write("WAVEfmt ", 8);
  h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(rate, 24);
  h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write("data", 36); h.writeUInt32LE(data.length, 40);
  return Buffer.concat([h, data]);
}
