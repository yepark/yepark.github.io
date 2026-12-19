import UIKit

// MARK: - 막대 하나

/// 회색 막대 위로 밝은 띠가 지나가는 UIKit 스켈레톤 뷰.
/// 띠는 CAGradientLayer를 막대 너비만큼 만들어 좌우로 옮긴다.
/// (locations 값은 문서상 0과 1 사이여야 하므로 locations를 움직이지 않는다.)
final class SkeletonView: UIView {
    private let band = CAGradientLayer()
    private var animatedWidth: CGFloat = -1

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = .secondarySystemFill
        layer.cornerRadius = 6
        clipsToBounds = true

        band.startPoint = CGPoint(x: 0, y: 0.5)
        band.endPoint = CGPoint(x: 1, y: 0.5)
        band.locations = [0.3, 0.5, 0.7]
        layer.addSublayer(band)

        // 자리표시는 화면 읽기 대상이 아니다. 셀이나 화면에서 상태를 알린다.
        isAccessibilityElement = false

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reduceMotionChanged),
            name: UIAccessibility.reduceMotionStatusDidChangeNotification,
            object: nil
        )
        _ = registerForTraitChanges([UITraitUserInterfaceStyle.self]) { (view: SkeletonView, _: UITraitCollection) in
            view.updateColors()
        }
        updateColors()
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        band.frame = bounds
        // 너비가 바뀔 때만 다시 건다. 레이아웃마다 다시 걸면 띠가 처음부터 다시 출발한다.
        if bounds.width != animatedWidth { updateAnimation() }
    }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        updateAnimation()
    }

    @objc nonisolated private func reduceMotionChanged() {
        Task { @MainActor in self.updateAnimation() }
    }

    private func updateColors() {
        let highlight = UIColor.systemBackground
            .withAlphaComponent(0.6)
            .resolvedColor(with: traitCollection)
        band.colors = [UIColor.clear.cgColor, highlight.cgColor, UIColor.clear.cgColor]
    }

    private func updateAnimation() {
        band.removeAnimation(forKey: "shimmer")
        animatedWidth = bounds.width

        // 화면에 없거나 움직임 줄이기가 켜져 있으면 정지한 회색 막대만 남긴다
        guard window != nil, !UIAccessibility.isReduceMotionEnabled, bounds.width > 0 else {
            band.isHidden = true
            return
        }
        band.isHidden = false

        let animation = CABasicAnimation(keyPath: "transform.translation.x")
        animation.fromValue = -bounds.width
        animation.toValue = bounds.width
        animation.duration = 1.2
        animation.repeatCount = .infinity
        animation.isRemovedOnCompletion = false
        band.add(animation, forKey: "shimmer")
    }
}

// MARK: - 셀

/// 실제 셀과 같은 자리에 썸네일 하나, 막대 세 줄을 놓는다.
final class SkeletonCell: UITableViewCell {
    static let reuseIdentifier = "SkeletonCell"

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        selectionStyle = .none

        let thumbnail = SkeletonView()
        let title = SkeletonView()
        let summary = SkeletonView()
        let author = SkeletonView()

        let lines = UIStackView(arrangedSubviews: [title, summary, author])
        lines.axis = .vertical
        lines.alignment = .leading
        lines.spacing = 8

        let row = UIStackView(arrangedSubviews: [thumbnail, lines])
        row.alignment = .top
        row.spacing = 12
        row.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(row)

        NSLayoutConstraint.activate([
            row.leadingAnchor.constraint(equalTo: contentView.layoutMarginsGuide.leadingAnchor),
            row.trailingAnchor.constraint(equalTo: contentView.layoutMarginsGuide.trailingAnchor),
            row.topAnchor.constraint(equalTo: contentView.topAnchor, constant: 10),
            row.bottomAnchor.constraint(equalTo: contentView.bottomAnchor, constant: -10),

            thumbnail.widthAnchor.constraint(equalToConstant: 44),
            thumbnail.heightAnchor.constraint(equalToConstant: 44),

            // 막대 길이를 실제 글의 줄 길이와 비슷하게 다르게 둔다
            title.heightAnchor.constraint(equalToConstant: 14),
            title.widthAnchor.constraint(equalTo: lines.widthAnchor, multiplier: 0.7),
            summary.heightAnchor.constraint(equalToConstant: 12),
            summary.widthAnchor.constraint(equalTo: lines.widthAnchor),
            author.heightAnchor.constraint(equalToConstant: 10),
            author.widthAnchor.constraint(equalTo: lines.widthAnchor, multiplier: 0.3),
        ])

        // 셀과 그 안의 막대를 VoiceOver가 건너뛰게 한다. 상태는 화면이 알린다.
        isAccessibilityElement = false
        accessibilityElementsHidden = true
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }
}

// MARK: - 화면

/// 로딩 중에는 스켈레톤 셀 6개를, 끝나면 실제 글을 보여 준다.
final class SkeletonDemoViewController: UITableViewController {
    private var articles: [Article] = []
    private var isLoading = true
    private let service: ArticleService

    init(service: ArticleService = ArticleService(delay: .seconds(2))) {
        self.service = service
        super.init(style: .plain)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "새 글"
        tableView.register(SkeletonCell.self, forCellReuseIdentifier: SkeletonCell.reuseIdentifier)
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: "ArticleCell")

        Task {
            let loaded = (try? await service.fetch()) ?? []
            articles = loaded
            isLoading = false
            UIView.transition(with: tableView, duration: 0.25, options: .transitionCrossDissolve) {
                self.tableView.reloadData()
            }
            UIAccessibility.post(notification: .announcement, argument: "글 \(loaded.count)개를 불러왔어요")
        }
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        if isLoading {
            UIAccessibility.post(notification: .announcement, argument: "글 목록을 불러오는 중")
        }
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        isLoading ? 6 : articles.count
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        if isLoading {
            return tableView.dequeueReusableCell(withIdentifier: SkeletonCell.reuseIdentifier, for: indexPath)
        }
        let cell = tableView.dequeueReusableCell(withIdentifier: "ArticleCell", for: indexPath)
        var config = UIListContentConfiguration.subtitleCell()
        config.text = articles[indexPath.row].title
        config.secondaryText = articles[indexPath.row].summary
        config.image = UIImage(systemName: articles[indexPath.row].symbol)
        cell.contentConfiguration = config
        return cell
    }

    override func tableView(_ tableView: UITableView, shouldHighlightRowAt indexPath: IndexPath) -> Bool {
        !isLoading   // 로딩 중에는 행을 눌러도 아무 일도 일어나지 않는다
    }
}
