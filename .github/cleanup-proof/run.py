from pathlib import Path
import subprocess, sys

root = Path(__file__).resolve().parents[2]
proof = Path(__file__).resolve().parent
label = sys.argv[1]
source = (subprocess.check_output(["git", "show", "a3693358f43373b9e91bf43f3522ba97529a512f:Llama/HF/HFCache.swift"], cwd=root, text=True)
          if label == "baseline" else (root / "Llama/HF/HFCache.swift").read_text())
start = source.index("  private static func cleanEmptyDirs(")
end = source.index("\n  // MARK: - Discovery", start)
function = source[start:end].strip().replace("private static func", "static func")
function = function.replace("FileManager.default", "ObservedFileManager.shared")
body = (proof / "harness.swift").read_text().replace("// FUNCTION", "enum CacheUnderTest {\n" + function + "\n}")
(proof / "main.swift").write_text(body)
subprocess.run(["swiftc", "-swift-version", "5", str(proof / "main.swift"), "-o", str(proof / "proof")], check=True)
result = subprocess.run([str(proof / "proof")], capture_output=True, text=True)
label = sys.argv[1]
(proof / f"{label}.log").write_text(result.stdout + result.stderr)
print(result.stdout)
print(result.stderr, end="")
print("exit:", result.returncode)
raise SystemExit(result.returncode)
