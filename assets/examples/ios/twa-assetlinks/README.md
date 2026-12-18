# twa-assetlinks

TWA가 주소 표시줄 없이 열리려면 사이트의 `/.well-known/assetlinks.json`이 앱의 서명 지문을 허락해야 한다.
이 예제는 keytool로 키를 만들고, 파일을 생성하고, 호스팅 상태별로 검증 조건을 검사한다.

필요한 것: JDK(keytool), Node 18 이상

```bash
./demo.sh
```

직접 쓰기:

```bash
node assetlinks.mjs generate com.example.notes AA:BB:...:FF
node assetlinks.mjs check https://example.com/.well-known/assetlinks.json com.example.notes AA:BB:...:FF
```

`check`는 Android의 검증을 그대로 재현하지 않는다. 문서에 적힌 호스팅 조건(HTTPS, 리디렉션 없음,
application/json, 패키지와 지문 일치)을 미리 확인하는 도구다.
