import argparse
from pathlib import Path
import selectors
import shutil
import subprocess
import tempfile
import time


def run(*arguments):
    return subprocess.run(arguments, check=True, capture_output=True, text=True).stdout


def launch(device, expected, timeout=15):
    process = subprocess.Popen(
        ["xcrun", "simctl", "launch", "--console-pty", device, "example.yep.FrameworkConsumer"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    output = []
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    found = False
    while time.monotonic() < deadline:
        if selector.select(timeout=0.1):
            line = process.stdout.readline()
            if not line:
                break
            output.append(line)
            if expected in "".join(output):
                found = True
                break
        if process.poll() is not None:
            output.append(process.stdout.read())
            found = expected in "".join(output)
            break
    subprocess.run(
        ["xcrun", "simctl", "terminate", device, "example.yep.FrameworkConsumer"],
        capture_output=True,
    )
    if process.poll() is None:
        process.terminate()
    process.communicate(timeout=5)
    selector.close()
    assert found, "".join(output)
    return "".join(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", help="a booted iOS simulator UDID")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    app = root / "build/DerivedData/Build/Products/Debug-iphonesimulator/FrameworkConsumer.app"
    assert app.is_dir(), "Run bash build.sh first"
    run("xcrun", "simctl", "install", args.device, str(app))
    print(launch(args.device, "Hello from Greeter"))
    print("PASS: embedded Greeter executed")
    with tempfile.TemporaryDirectory(prefix="framework-missing-") as directory:
        broken = Path(directory) / "Broken.app"
        shutil.copytree(app, broken)
        shutil.rmtree(broken / "Frameworks/Greeter.framework")
        run("xcrun", "simctl", "install", args.device, str(broken))
        print(launch(args.device, "Library not loaded: @rpath/Greeter.framework/Greeter"))
        print("PASS: removing embedded framework reproduced dyld failure")
    run("xcrun", "simctl", "install", args.device, str(app))


if __name__ == "__main__":
    main()
