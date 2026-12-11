import * as nodeFs from "node:fs";

const MAX_MOCKUP_BYTES = 16 * 1024 * 1024;

// `file` is the canonical path already confined to the selected design directory.
export function readMockupAsset(file, fs = nodeFs, platform = process.platform) {
  const { O_RDONLY, O_NOFOLLOW = 0, O_NONBLOCK = 0 } = fs.constants;
  const fd = fs.openSync(file, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
  try {
    const info = fs.fstatSync(fd, { bigint: true });
    if (!info.isFile() || info.size > BigInt(MAX_MOCKUP_BYTES)) throw new Error("invalid mockup asset");
    // Verify the opened object before reading it. Linux can resolve the descriptor
    // itself; elsewhere verify the name and identity in the trusted local worktree.
    if (platform === "linux") {
      if (fs.realpathSync(`/proc/self/fd/${fd}`) !== file) throw new Error("mockup asset changed during open");
    } else {
      const named = fs.lstatSync(file, { bigint: true });
      if (!named.isFile() || named.dev !== info.dev || named.ino !== info.ino || fs.realpathSync(file) !== file) {
        throw new Error("mockup asset changed during open");
      }
    }
    const size = Number(info.size);
    const body = Buffer.alloc(size + 1);
    let n = 0;
    while (n < body.length) {
      const count = fs.readSync(fd, body, n, body.length - n, null);
      if (!count) break;
      n += count;
    }
    if (n !== size) throw new Error("mockup asset changed size while reading");
    return body.subarray(0, n);
  } finally {
    fs.closeSync(fd);
  }
}
