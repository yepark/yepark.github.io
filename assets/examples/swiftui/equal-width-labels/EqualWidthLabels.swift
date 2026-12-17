import SwiftUI

// MARK: - 데이터

struct Field: Identifiable {
    let label: String
    let value: String
    var id: String { label }

    static let samples = [
        Field(label: "이름", value: "홍길동"),
        Field(label: "이메일 주소", value: "hong@example.com"),
        Field(label: "휴대전화", value: "010-0000-0000"),
        Field(label: "가입일", value: "2026년 12월 17일"),
    ]

    static let shortSamples = [
        Field(label: "이름", value: "홍길동"),
        Field(label: "메일", value: "hong@example.com"),
        Field(label: "전화", value: "010-0000-0000"),
        Field(label: "가입", value: "2026년 12월 17일"),
    ]
}

// MARK: - PreferenceKey

/// 자식들이 올린 너비 중 가장 큰 값을 남긴다.
struct MaxWidthKey: PreferenceKey {
    static let defaultValue: CGFloat = 0

    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) {
        value = max(value, nextValue())
    }
}

/// 흔한 실수: 앞의 값을 버리고 다음 값으로 덮어쓴다.
struct LastWidthKey: PreferenceKey {
    static let defaultValue: CGFloat = 0

    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) {
        value = nextValue()
    }
}

// MARK: - 측정 수정자

extension View {
    /// 이 뷰가 배치된 너비를 key로 올린다. 배경은 원래 뷰와 같은 크기를 제안받는다.
    func reportWidth<Key: PreferenceKey>(to key: Key.Type) -> some View where Key.Value == CGFloat {
        background {
            GeometryReader { proxy in
                Color.clear.preference(key: key, value: proxy.size.width)
            }
        }
    }
}

// MARK: - 라벨 줄 맞추기

enum MeasurePoint {
    /// 너비를 맞추지 않는다.
    case none
    /// 글자 본래 너비를 잰 뒤 frame을 씌운다.
    case beforeFrame
    /// frame을 씌운 뒤에 잰다. 한번 넓어지면 줄지 않는다.
    case afterFrame
}

struct LabeledRows<Key: PreferenceKey>: View where Key.Value == CGFloat {
    let title: String
    let fields: [Field]
    var measure: MeasurePoint = .beforeFrame

    @State private var labelWidth: CGFloat? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.headline)
            ForEach(fields) { field in
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    label(field.label)
                    Text(field.value)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .onPreferenceChange(Key.self) { width in
            print("[\(title)] onPreferenceChange: \(width)")
            labelWidth = width
        }
    }

    @ViewBuilder
    private func label(_ text: String) -> some View {
        switch measure {
        case .none:
            Text(text)
                .foregroundStyle(.secondary)
        case .beforeFrame:
            Text(text)
                .foregroundStyle(.secondary)
                .fixedSize()
                .reportWidth(to: Key.self)
                .frame(width: labelWidth, alignment: .leading)
        case .afterFrame:
            Text(text)
                .foregroundStyle(.secondary)
                .fixedSize()
                .frame(width: labelWidth, alignment: .leading)
                .reportWidth(to: Key.self)
        }
    }
}

// MARK: - Grid로 같은 결과 얻기

struct GridRows: View {
    let title: String
    let fields: [Field]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.headline)
            Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 12, verticalSpacing: 8) {
                ForEach(fields) { field in
                    GridRow {
                        Text(field.label)
                            .foregroundStyle(.secondary)
                        Text(field.value)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
            }
        }
    }
}

// MARK: - 비교용 한 장

struct ComparisonSheet: View {
    let fields: [Field]

    var body: some View {
        VStack(alignment: .leading, spacing: 24) {
            LabeledRows<MaxWidthKey>(title: "A. 맞추지 않음", fields: fields, measure: .none)
            LabeledRows<MaxWidthKey>(title: "B. 최댓값, frame 앞에서 측정", fields: fields)
            LabeledRows<LastWidthKey>(title: "C. 마지막 값으로 덮어쓰기", fields: fields)
            LabeledRows<MaxWidthKey>(title: "D. frame 뒤에서 측정", fields: fields, measure: .afterFrame)
            GridRows(title: "E. Grid", fields: fields)
        }
        .padding(20)
        .frame(width: 360, alignment: .leading)
    }
}
