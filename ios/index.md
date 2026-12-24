---
title: "iOS"
description: "Auto Layout과 화면 전환, Core Data와 네트워크, Keychain과 App Attest, 테스트와 프레임워크 배포, 기기 안의 AI, Apple MDM, PWA·TWA까지 iOS 앱 개발 글을 상황별로 고를 수 있습니다."
nav_order: 3
has_children: true
permalink: /ios/
adsense_exclude: true
has_toc: false
last_modified_at: 2026-12-18
last_modified_date: 2026-12-18
study_groups:
  - id: screens
    title: "화면 구성과 앱 설계"
    description: "제약 배치에서 화면 전환으로 진행하고 JSON으로 화면을 만드는 방식까지 살펴본다."
  - id: storage-network
    title: "저장과 네트워크"
    description: "데이터 표현, Core Data 저장, Alamofire 요청, 외부 링크 진입과 백그라운드 새로 고침을 연결한다."
  - id: security
    title: "앱과 사용자 데이터 보호"
    description: "Keychain에 비밀을 저장하고 App Attest로 서버 요청의 출처를 확인한다."
  - id: testing-build
    title: "테스트와 배포"
    description: "함수와 화면을 검증하고 프레임워크 배포와 빌드 자동화로 이어진다."
  - id: apple-ai
    title: "Apple 플랫폼 AI"
    description: "기기에서 모델을 실행하고 앱 기능을 시스템과 연결한다."
  - id: device-management
    title: "조직의 기기 관리"
    description: "Apple MDM 연재에서 등록, 정책, 앱 배포와 운영을 차례로 다룬다."
  - id: web-apps
    title: "웹 앱으로 배포하기"
    description: "PWA로 웹을 설치·오프라인 앱으로 만들고, TWA로 Android 앱에 담아 스토어에 올린다."
---

# iOS

앱 하나가 사용자 손에 닿기까지 거치는 일을 일곱 묶음으로 나눴다. 화면을 놓고, 데이터를 저장하고 주고받고, 비밀을 지키고, 테스트해서 배포한다. 여기에 기기 안의 AI, 회사 기기 관리(MDM), 네이티브 앱 대신 웹 앱으로 배포하는 방법을 더했다.

UIKit과 시스템 프레임워크를 다루는 글이 중심이다. Swift 문법은 [Swift](/swift/)에, SwiftUI로 화면을 만드는 실습은 [SwiftUI](/swiftui/)에 있다.

## 지금 막힌 곳에서 시작하기

| 상황 | 먼저 읽을 글 |
| --- | --- |
| 글자가 길어지면 옆 뷰가 찌그러진다 | [Auto Layout 우선순위](/ios/auto-layout/) |
| 앱 배포 없이 화면 내용을 바꾸고 싶다 | [DivKit 처음 시작하기](/ios/divkit-playground-events/) |
| 예전에 저장한 JSON이 새 버전에서 안 읽힌다 | [Codable 데이터 마이그레이션](/ios/nscoding-codable/) |
| 빌드는 되는데 실행하면 프레임워크를 못 찾는다 | [프레임워크 임베드 오류](/ios/fix-framework/) |
| 토큰을 어디에 저장할지 모르겠다 | [Keychain](/ios/keychain/) |
| 링크를 눌렀는데 앱이 열리지 않는다 | [Universal Links](/ios/universal-links/) |
| 앱을 열기 전에 새 내용을 받아 두고 싶다 | [백그라운드 새로 고침](/ios/bg-task-scheduler/) |
| 통과하는 테스트가 정말 잘못을 잡는지 의심된다 | [XCTest와 UI 테스트](/ios/unit-test/) |
| 스토어 심사 없이 홈 화면 앱과 오프라인 화면이 필요하다 | [PWA 만들기](/ios/pwa/) |

순서대로 공부한다면 화면 묶음의 Auto Layout과 Coordinator를 읽고 저장·네트워크로 넘어간다. 보안과 테스트는 앱에 로그인이 생길 때 함께 읽는 편이 이해하기 쉽다.

{% include series-list.html heading="학습 경로" %}
