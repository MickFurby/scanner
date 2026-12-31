// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

enum USB {
    enum Problem: Error { case driver, discovery, incomplete }

    // Only one stream is piped. Drain it while the helper is still running.
    private static func run(_ args: [String], in folder: URL? = nil) throws -> String {
        let contents = Bundle.main.bundleURL.appendingPathComponent("Contents")
        let libs = contents.appendingPathComponent("Frameworks")
        let config = contents.appendingPathComponent("Resources/sane.d")
        guard !contents.path.contains(":"),
              FileManager.default.isReadableFile(atPath: libs.appendingPathComponent("libsane-fujitsu.1.so").path)
        else { throw Problem.driver }
        let helper = Process()
        helper.executableURL = contents.appendingPathComponent("MacOS/scanimage")
        helper.environment = ["LC_ALL": "C", "LD_LIBRARY_PATH": libs.path,
                              "SANE_CONFIG_DIR": config.path, "SANE_DEBUG_FUJITSU": "5",
                              "IX2500_SEQUENTIAL_DUPLEX": "1"]
        helper.arguments = args
        helper.currentDirectoryURL = folder ?? config
        let pipe = Pipe()
        helper.standardInput = FileHandle.nullDevice
        if folder == nil {
            helper.standardOutput = pipe
            helper.standardError = FileHandle.nullDevice
        } else {
            helper.standardOutput = FileHandle.nullDevice
            helper.standardError = pipe
        }
        try helper.run()
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        helper.waitUntilExit()
        guard helper.terminationReason == .exit, helper.terminationStatus == 0 else {
            throw Problem.driver
        }
        return String(decoding: data, as: UTF8.self)
    }

    static func discover() throws -> String {
        let ids = try run(["-f", "%d%n"]).split(separator: "\n")
            .filter { $0.hasPrefix("fujitsu:ScanSnap iX2500:") }
        guard ids.count == 1 else { throw Problem.discovery }
        return String(ids[0])
    }

    static func scan(into folder: URL) throws -> [URL] {
        let device = try discover()
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false,
                                               attributes: [.posixPermissions: 0o700])
        let events = try run(["-d", device, "--source", "ADF Duplex", "--mode", "Color",
                              "--resolution", "300", "--page-width", "210", "--page-height", "297",
                              "-x", "210", "-y", "297", "--format=png", "--batch=side-%04d.png"],
                             in: folder)
        return try validate(events, in: folder)
    }

    static func validate(_ events: String, in folder: URL) throws -> [URL] {
        var count = 0, pairs = 0
        var empty = false, finished = false
        for line in events.split(separator: "\n") {
            if line.contains("iX2500: duplex pixels") {
                guard !empty, count == pairs * 2 + 1, line.hasSuffix("duplex pixels distinct")
                else { throw Problem.incomplete }
                pairs += 1
            } else if line.hasPrefix("Scanned page ") {
                guard !empty, line == "Scanned page \(count + 1). (scanner status = 5)"
                else { throw Problem.incomplete }
                count += 1
            } else if line.hasPrefix("scanimage: sane_start:") {
                guard !empty, line == "scanimage: sane_start: Document feeder out of documents"
                else { throw Problem.incomplete }
                empty = true
            } else if line.hasPrefix("Batch terminated") {
                guard empty, !finished, line == "Batch terminated, \(count) pages scanned"
                else { throw Problem.incomplete }
                finished = true
            }
        }
        let files = try FileManager.default.contentsOfDirectory(atPath: folder.path)
        guard finished, count > 0, count == pairs * 2,
              files.filter({ $0.hasSuffix(".png") }).count == count,
              !files.contains(where: { $0.hasSuffix(".part") }) else { throw Problem.incomplete }
        var pages = [URL]()
        for number in 1...count {
            let page = folder.appendingPathComponent(String(format: "side-%04d.png", number))
            _ = try raster(page, limit: 128)
            if number.isMultiple(of: 2),
               FileManager.default.contentsEqual(atPath: pages[number - 2].path, andPath: page.path) {
                throw Problem.incomplete
            }
            pages.append(page)
        }
        return pages
    }

    static func test(_ inputs: [URL], in folder: URL) throws {
        guard try run(["-V"]).contains("1.4.0") else { throw Problem.driver }
        let dir = folder.appendingPathComponent("Synthetic batch")
        let fm = FileManager.default
        try fm.createDirectory(at: dir, withIntermediateDirectories: false)
        for (index, url) in inputs.enumerated() {
            try fm.copyItem(at: url, to: dir.appendingPathComponent("side-000\(index + 1).png"))
        }
        let events = """
        Scanned page 1. (scanner status = 5)
        [fujitsu] iX2500: duplex pixels distinct
        Scanned page 2. (scanner status = 5)
        scanimage: sane_start: Document feeder out of documents
        Batch terminated, 2 pages scanned
        """
        guard try validate(events, in: dir).count == 2 else { throw Failure.verification }
        func reject(_ text: String) throws {
            do {
                _ = try validate(text, in: dir)
                throw Failure.verification
            } catch Problem.incomplete {}
        }
        try reject(events.replacingOccurrences(of: "distinct", with: "IDENTICAL"))
        try reject(events.replacingOccurrences(of: "page 2", with: "page 3"))
        try reject(events.replacingOccurrences(of: "Document feeder out of documents", with: "Jam"))
        try reject(String(events.prefix(80)))
        try Data().write(to: dir.appendingPathComponent("side-0003.png.part"))
        try reject(events)
        try fm.removeItem(at: dir.appendingPathComponent("side-0003.png.part"))
        try Data(contentsOf: inputs[0]).write(to: dir.appendingPathComponent("side-0002.png"))
        try reject(events)
        print("Bundled SANE and synthetic duplex checks passed.")
    }
}
