final class Session {
    var token = ""
}

actor Uploader {
    func send(_ session: Session) {
        print(session.token)
    }
}

func login(uploader: Uploader) async {
    let session = Session()
    session.token = "A"
    await uploader.send(session)
    session.token = "B"
}
