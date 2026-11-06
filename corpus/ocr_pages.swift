import AppKit
import Foundation
import PDFKit
import Vision

struct PageResult: Encodable {
    let page: Int
    let text: String
    let error: String?
}

let arguments = Array(CommandLine.arguments.dropFirst())
guard arguments.count >= 2 else {
    fputs("usage: ocr-pages [--png-dir DIR] FILE.pdf PAGE [PAGE...]\n", stderr)
    exit(2)
}

var pngDirectory: URL?
var position = 0
if arguments[0] == "--png-dir" {
    guard arguments.count >= 4 else {
        fputs("usage: ocr-pages [--png-dir DIR] FILE.pdf PAGE [PAGE...]\n", stderr)
        exit(2)
    }
    pngDirectory = URL(fileURLWithPath: arguments[1], isDirectory: true)
    try? FileManager.default.createDirectory(at: pngDirectory!, withIntermediateDirectories: true)
    position = 2
}

let pdfURL = URL(fileURLWithPath: arguments[position])
let pageNumbers = arguments[(position + 1)...].compactMap { Int($0) }
guard let document = PDFDocument(url: pdfURL) else {
    fputs("could not open \(pdfURL.path)\n", stderr)
    exit(1)
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
for pageNumber in pageNumbers {
    try autoreleasepool {
        let result = recognize(document: document, pageNumber: pageNumber, pngDirectory: pngDirectory, pdfURL: pdfURL)
        let data = try encoder.encode(result)
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data([0x0A]))
    }
}

func recognize(document: PDFDocument, pageNumber: Int, pngDirectory: URL?, pdfURL: URL) -> PageResult {
    guard pageNumber >= 1, let page = document.page(at: pageNumber - 1) else {
        return PageResult(page: pageNumber, text: "", error: "page not in document")
    }
    guard let image = render(page: page) else {
        return PageResult(page: pageNumber, text: "", error: "could not render page")
    }
    if let pngDirectory {
        let name = "\(pdfURL.deletingPathExtension().lastPathComponent)-p\(pageNumber).png"
        if let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) {
            try? png.write(to: pngDirectory.appendingPathComponent(name))
        }
    }
    do {
        let lines = try readLines(from: image)
        return PageResult(page: pageNumber, text: lines, error: nil)
    } catch {
        return PageResult(page: pageNumber, text: "", error: error.localizedDescription)
    }
}

func readLines(from image: CGImage) throws -> String {
    let url = FileManager.default.temporaryDirectory.appendingPathComponent("ocr-\(UUID().uuidString).png")
    guard let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else {
        throw NSError(domain: "ocr", code: 1, userInfo: [NSLocalizedDescriptionKey: "could not encode page image"])
    }
    try png.write(to: url)
    defer { try? FileManager.default.removeItem(at: url) }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = ["en-US"]
    let handler = VNImageRequestHandler(url: url, options: [:])
    try handler.perform([request])
    let lines = (request.results ?? []).sorted { earlier, later in
        if abs(earlier.boundingBox.midY - later.boundingBox.midY) > 0.012 {
            return earlier.boundingBox.midY > later.boundingBox.midY
        }
        return earlier.boundingBox.minX < later.boundingBox.minX
    }.compactMap { $0.topCandidates(1).first?.string }
    return lines.joined(separator: "\n")
}

func render(page: PDFPage) -> CGImage? {
    let media = page.bounds(for: .cropBox)
    let longSide = max(media.width, media.height)
    guard longSide > 0 else { return nil }
    let scale = min(2, 2000 / longSide)
    let width = max(1, Int((media.width * scale).rounded()))
    let height = max(1, Int((media.height * scale).rounded()))
    guard let context = CGContext(
        data: nil,
        width: width,
        height: height,
        bitsPerComponent: 8,
        bytesPerRow: 0,
        space: CGColorSpaceCreateDeviceRGB(),
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    ) else { return nil }
    context.setFillColor(gray: 1, alpha: 1)
    context.fill(CGRect(x: 0, y: 0, width: width, height: height))
    context.translateBy(x: -media.minX * scale, y: -media.minY * scale)
    context.scaleBy(x: scale, y: scale)
    page.draw(with: .cropBox, to: context)
    return context.makeImage()
}
