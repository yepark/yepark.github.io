"""암호 정책 프로파일 페이로드와 DDM 암호 선언을 Apple 스키마로 키마다 비교하고,
프로파일 값을 DDM 선언으로 옮길 때 생기는 차이와 선언 두 개가 합쳐지는 결과를 본다.

python3 compare_passcode.py
"""
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).parent
LEGACY = yaml.safe_load((HERE / "schema/com.apple.mobiledevice.passwordpolicy.yaml").read_text())
DDM = yaml.safe_load((HERE / "schema/passcode.settings.yaml").read_text())

# 프로파일 키 -> (DDM 키, 값 변환). 이름이 다른 키는 두 스키마의 설명문을 읽고 짝지었다.
PAIRS = {
    "forcePIN": ("RequirePasscode", lambda v: v),
    "allowSimple": ("RequireComplexPasscode", lambda v: not v),  # 같은 조건을 반대로 표현
    "requireAlphanumeric": ("RequireAlphanumericPasscode", lambda v: v),
    "minLength": ("MinimumLength", lambda v: v),
    "minComplexChars": ("MinimumComplexCharacters", lambda v: v),
    "maxFailedAttempts": ("MaximumFailedAttempts", lambda v: v),
    "maxInactivity": ("MaximumInactivityInMinutes", lambda v: v),
    "maxGracePeriod": ("MaximumGracePeriodInMinutes", lambda v: v),
    "maxPINAgeInDays": ("MaximumPasscodeAgeInDays", lambda v: v),
    "pinHistory": ("PasscodeReuseLimit", lambda v: v),
    "minutesUntilFailedLoginReset": ("FailedAttemptsResetInMinutes", lambda v: v),
    "changeAtNextAuth": ("ChangeAtNextAuth", lambda v: v),
    "customRegex": ("CustomRegex", lambda v: v),
}


def keys(schema):
    return {k["key"]: k for k in schema["payloadkeys"]}


def ios(k):
    os_ = (k.get("supportedOS") or {}).get("iOS") or {}
    return os_.get("introduced", "-")


def rng(k):
    r = k.get("range")
    return f"{r['min']}~{r['max']}" if r else "-"


L, D = keys(LEGACY), keys(DDM)


def compare():
    print("== 1. 키 짝과 스키마 값 (iOS)")
    print(f"{'프로파일 키':<29}{'DDM 키':<29}{'범위':<14}{'기본값':<18}{'DDM iOS':<8}{'combine'}")
    diffs = []
    for lk, (dk, _) in PAIRS.items():
        a, b = L[lk], D[dk]
        r = rng(a) if rng(a) == rng(b) else f"{rng(a)}|{rng(b)}"
        da, db = a.get("default", "없음"), b.get("default", "없음")
        if lk == "allowSimple":
            da = f"{da}(반대)"
        dflt = str(da) if str(da) == str(db) else f"{da}|{db}"
        print(f"{lk:<29}{dk:<29}{r:<14}{dflt:<18}{ios(b):<8}{b.get('combinetype', '-')}")
        if "|" in r:
            diffs.append(f"범위가 다름: {lk} {rng(a)}, {dk} {rng(b)}")
        if "|" in dflt and lk != "allowSimple":
            diffs.append(f"기본값이 다름: {lk} {da}, {dk} {db}")
    left_l = set(L) - set(PAIRS)
    left_d = set(D) - {dk for dk, _ in PAIRS.values()}
    print(f"짝 없는 키: 프로파일 {sorted(left_l) or '없음'}, DDM {sorted(left_d) or '없음'}")
    na = [lk for lk in PAIRS if ios(L[lk]) == "n/a"]
    print(f"iOS에서 introduced: n/a (macOS 전용): {na}")
    print("\n".join(["차이:"] + ["  " + d for d in diffs]))
    return diffs


def implicit(src):
    """src에 없는 키 가운데, 프로파일 스키마에는 기본값이 있는데 DDM 쪽은 '없음'이거나 다른 것."""
    out = []
    for lk, (dk, conv) in PAIRS.items():
        if lk in src or ios(L[lk]) == "n/a":
            continue
        da, db = L[lk].get("default"), D[dk].get("default")
        if da is not None and (db is None or conv(da) != db):
            out.append((lk, da, dk, db))
    return out


def convert(name, src):
    print(f"\n== 2. 프로파일 -> DDM 변환: {name}")
    payload = {PAIRS[k][0]: PAIRS[k][1](v) for k, v in src.items()}
    print(f"  DDM Payload: {payload}")
    for lk, da, dk, db in implicit(src):
        print(f"  주의: {lk} 생략 = 프로파일 기본값 {da}. {dk} 생략 = 스키마 기본값 {db if db is not None else '없음'}")
        note = [x.strip() for x in D[dk]["content"].split(". ") if "absence" in x]
        print(f"        {dk} 설명문: {note[0] if note else '(생략 시 동작 설명 없음)'}")
    return payload


# 값이 어느 쪽일 때 더 엄격한가. 스키마에는 없고, 각 키의 설명문을 읽고 정한 것이다.
STRICTER = {
    "MinimumLength": "큰 값",              # 최소 길이
    "MinimumComplexCharacters": "큰 값",   # 특수 문자 최소 개수
    "PasscodeReuseLimit": "큰 값",         # 검사하는 과거 암호 개수
    "MaximumFailedAttempts": "작은 값",    # 초기화까지 허용하는 실패 횟수
    "MaximumInactivityInMinutes": "작은 값",
    "MaximumGracePeriodInMinutes": "작은 값",
    "MaximumPasscodeAgeInDays": "작은 값",
}


def direction():
    print("\n== 3. combinetype이 고르는 값과 '더 엄격한 값' 비교 (iOS 키)")
    for k, want in STRICTER.items():
        ct = D[k]["combinetype"]
        got = "큰 값" if ct == "number-max" else "작은 값"
        mark = "같음" if got == want else "반대"
        print(f"  {k:<28}{ct:<11} -> {got}, 엄격한 쪽 {want}: {mark}")
        if mark == "반대":
            print(f"    설명문: {D[k]['content']}")


def combine(*payloads):
    out = {}
    for p in payloads:
        for k, v in p.items():
            ct = D[k].get("combinetype")
            if k not in out:
                out[k] = v
            elif ct == "number-max":
                out[k] = max(out[k], v)
            elif ct == "number-min":
                out[k] = min(out[k], v)
            elif ct == "boolean-or":
                out[k] = out[k] or v
            else:
                raise ValueError(f"{k}: combinetype {ct}")
    return out


if __name__ == "__main__":
    print(f"Python {sys.version.split()[0]}, PyYAML {yaml.__version__}")
    print(f"프로파일 페이로드 iOS: {LEGACY['payload']['supportedOS']['iOS'].get('introduced')}~, "
          f"deprecated {LEGACY['payload']['supportedOS']['iOS'].get('deprecated')}; "
          f"DDM 선언 iOS {DDM['payload']['supportedOS']['iOS']['introduced']}~, apply={DDM['payload'].get('apply')}\n")
    compare()

    # 글의 PASSCODE 예제와 같은 값
    post = {"forcePIN": True, "allowSimple": False, "minLength": 6, "maxFailedAttempts": 10,
            "maxInactivity": 5, "maxGracePeriod": 1, "pinHistory": 3}
    a = convert("글의 예제 그대로", post)
    lean = {k: v for k, v in post.items() if k != "maxGracePeriod"}
    convert("maxGracePeriod를 뺀 사본", lean)

    direction()
    print("\n== 4. 선언 두 개가 합쳐질 때 (combinetype대로 계산)")
    b = {"RequirePasscode": True, "MinimumLength": 8, "MaximumFailedAttempts": 6,
         "MaximumInactivityInMinutes": 10, "PasscodeReuseLimit": 5}
    print(f"  A: {a}")
    print(f"  B: {b}")
    print(f"  결과: {combine(a, b)}")
