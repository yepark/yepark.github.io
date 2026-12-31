# 암호 정책: 프로파일 페이로드와 DDM 선언을 스키마로 비교하기

블로그 글 [MDM 프로파일과 정책 프로파일](https://yepark.github.io/ios/mdm/mdm-policy-profiles/)의 예제다.
`com.apple.mobiledevice.passwordpolicy`(프로파일)와 `com.apple.configuration.passcode.settings`(DDM)의
Apple 스키마를 키마다 맞대어 보고, 프로파일 값을 DDM으로 옮길 때와 선언 두 개가 합쳐질 때를 계산한다.

| 파일 | 하는 일 |
| --- | --- |
| `compare_passcode.py` | 1) 키 짝마다 범위·기본값·iOS 도입 버전·combinetype 비교 2) 글의 예제 값을 DDM으로 변환하고 생략한 키의 의미가 달라지는지 확인 3) combinetype이 고르는 값이 더 엄격한 값인지 비교 4) 선언 두 개를 combinetype대로 합친 결과 |
| `out.txt` | 아래 환경에서의 출력 |
| `schema/` | Apple `device-management` 저장소 YAML 2개 사본, 라이선스, 출처(`SOURCE.txt`) |

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 compare_passcode.py
```

2026-12-31, Linux, Python 3.13.18, PyYAML 6.0.3에서 실행했다.

## 알아 둘 것

- 키 짝(`PAIRS`)은 두 스키마의 설명문을 읽고 사람이 정했다. 스키마에 짝 정보는 없다.
- "어느 쪽 값이 더 엄격한가"(`STRICTER`)도 스키마에 없는 판단이다. 각 키의 설명문을 읽고 정했다.
- 합치기 계산은 스키마의 `combinetype` 이름(number-max, number-min, boolean-or)을 그대로 따른 것이다. 기기에서 실제로 합쳐진 값을 본 것이 아니다.

## 하지 않는 것

- 기기에 설치하지 않는다. MDM 서버·DDM 서버와 통신하지 않는다.
- 같은 기기에 프로파일과 DDM 선언이 함께 있을 때의 동작은 다루지 않는다.
- 사용자 등록에서 강제되는 값(스키마 메모)은 계산에 넣지 않았다.
