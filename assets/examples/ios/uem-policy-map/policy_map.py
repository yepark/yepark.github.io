"""하나의 회사 정책을 Apple 구성 프로파일, Apple DDM, Android Management API 값으로 옮기고
각 플랫폼의 공식 스키마(sources/)에 적힌 범위·형식으로 검사한다.

sources/ 는 2027-01-02에 받은 공식 파일이다.
- Apple: github.com/apple/device-management (release 브랜치) YAML
- Android: androidmanagement.googleapis.com 디스커버리 문서 v1
"""
import json
import os
import sys

import yaml

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources")


def apple_keys(name):
    with open(os.path.join(SRC, name)) as f:
        doc = yaml.safe_load(f)
    out = {}

    def walk(items):
        for it in items or []:
            out[it["key"]] = it
            walk(it.get("subkeys"))
    walk(doc["payloadkeys"])
    return out


PROFILE = apple_keys("com.apple.mobiledevice.passwordpolicy.yaml")
RESTRICT = apple_keys("com.apple.applicationaccess.yaml")
DDM = apple_keys("passcode.settings.yaml")
with open(os.path.join(SRC, "androidmanagement-v1.json")) as f:
    ANDROID = json.load(f)
A_POLICY = ANDROID["schemas"]["Policy"]["properties"]
A_PW = ANDROID["schemas"]["PasswordRequirements"]["properties"]


def in_range(spec, value):
    r = spec.get("range")
    if not r:
        return True
    return r.get("min", value) <= value <= r.get("max", value)


def translate(policy):
    """policy = {"min_length": int, "lock_minutes": int, "camera": bool, "alnum": bool}"""
    warn = []
    prof = {"minLength": policy["min_length"], "maxInactivity": policy["lock_minutes"],
            "requireAlphanumeric": policy["alnum"]}
    restr = {"allowCamera": policy["camera"]}
    ddm = {"MinimumLength": policy["min_length"], "MaximumInactivityInMinutes": policy["lock_minutes"],
           "RequireAlphanumericPasscode": policy["alnum"]}
    for key, val in prof.items():
        if not in_range(PROFILE[key], val):
            warn.append(f"Apple 프로파일 {key}={val}: 스키마 범위 {PROFILE[key]['range']} 밖")
    for key, val in ddm.items():
        if not in_range(DDM[key], val):
            warn.append(f"Apple DDM {key}={val}: 스키마 범위 {DDM[key]['range']} 밖")
    if "allowCamera" not in DDM:
        warn.append("Apple DDM passcode.settings에는 카메라 키가 없음: allowCamera는 구성 프로파일(restrictions)로 보냄")
    if RESTRICT["allowCamera"].get("supportedOS", {}).get("iOS", {}).get("userenrollment", {}).get("mode") == "forbidden":
        warn.append("allowCamera는 사용자 등록(User Enrollment) 기기에는 쓸 수 없음")

    quality = "ALPHANUMERIC" if policy["alnum"] else "NUMERIC"
    assert quality in A_PW["passwordQuality"]["enum"]
    android = {
        "passwordPolicies": [{"passwordScope": "SCOPE_DEVICE", "passwordQuality": quality,
                              "passwordMinimumLength": policy["min_length"]}],
        "maximumTimeToLock": str(policy["lock_minutes"] * 60 * 1000),
        "cameraAccess": "CAMERA_ACCESS_USER_CHOICE" if policy["camera"] else "CAMERA_ACCESS_DISABLED",
    }
    assert A_POLICY["maximumTimeToLock"]["type"] == "string" and A_POLICY["maximumTimeToLock"]["format"] == "int64"
    assert android["cameraAccess"] in A_POLICY["cameraAccess"]["enum"]
    return {"apple_profile": {"passcode": prof, "restrictions": restr}, "apple_ddm": ddm,
            "android": android}, warn


def android_length_ignored(quality):
    """passwordMinimumLength 설명에 적힌 '적용되는 quality' 목록에 없는 값인가."""
    desc = A_PW["passwordMinimumLength"]["description"]
    listed = [q for q in A_PW["passwordQuality"]["enum"] if q in desc]
    return quality not in listed, listed


if __name__ == "__main__":
    print(ANDROID["revision"], file=sys.stderr)
