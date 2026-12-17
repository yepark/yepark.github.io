// Xcode의 iOS 앱 타깃에 EqualWidthLabels.swift와 함께 넣고 Preview로 확인한다.
// (main.swift는 macOS 렌더링 전용이므로 앱 타깃에 넣지 않는다.)
import SwiftUI

/// 라벨을 길게·짧게 바꿔 가며 frame 앞/뒤 측정의 차이를 본다.
struct EqualWidthPlayground: View {
    @State private var useShortLabels = false

    private var fields: [Field] {
        useShortLabels ? Field.shortSamples : Field.samples
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                Toggle("짧은 라벨", isOn: $useShortLabels)
                LabeledRows<MaxWidthKey>(title: "frame 앞에서 측정", fields: fields)
                LabeledRows<MaxWidthKey>(title: "frame 뒤에서 측정", fields: fields, measure: .afterFrame)
                GridRows(title: "Grid", fields: fields)
            }
            .padding()
        }
    }
}

/// 입력 화면: 라벨 열을 맞추고 오른쪽을 TextField로 채운다.
struct EditableProfileForm: View {
    @State private var name = ""
    @State private var email = ""
    @State private var phone = ""
    @State private var labelWidth: CGFloat? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            row("이름", text: $name)
            row("이메일 주소", text: $email)
            row("휴대전화", text: $phone)
        }
        .padding()
        .onPreferenceChange(MaxWidthKey.self) { width in
            labelWidth = width
        }
    }

    private func row(_ label: String, text: Binding<String>) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(label)
                .foregroundStyle(.secondary)
                .fixedSize()
                .reportWidth(to: MaxWidthKey.self)
                .frame(width: labelWidth, alignment: .leading)
            TextField(label, text: text)
                .textFieldStyle(.roundedBorder)
        }
    }
}

/// 같은 측정을 Form(List) 행 안에서 했을 때 값이 Form 밖까지 올라오는지 확인한다.
struct FormPreferenceCheck: View {
    @State private var name = ""
    @State private var email = ""
    @State private var receivedWidth: CGFloat = 0

    var body: some View {
        VStack(spacing: 0) {
            Text("Form 밖에서 받은 너비: \(String(format: "%.1f", receivedWidth))")
                .font(.footnote.monospaced())
                .padding(8)
            Form {
                Section("프로필") {
                    LabeledContent {
                        TextField("이름", text: $name)
                    } label: {
                        Text("이름").fixedSize().reportWidth(to: MaxWidthKey.self)
                    }
                    LabeledContent {
                        TextField("이메일 주소", text: $email)
                    } label: {
                        Text("이메일 주소").fixedSize().reportWidth(to: MaxWidthKey.self)
                    }
                }
            }
            .onPreferenceChange(MaxWidthKey.self) { width in
                receivedWidth = width
            }
        }
    }
}

#Preview("라벨 바꾸기") {
    EqualWidthPlayground()
}

#Preview("입력 화면") {
    EditableProfileForm()
}

#Preview("입력 화면, 큰 글자") {
    EditableProfileForm()
        .dynamicTypeSize(.accessibility3)
}

#Preview("Form 안에서") {
    FormPreferenceCheck()
}
