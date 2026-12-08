// Local OCR using macOS Vision. No page contents leave this computer.
// Build: swiftc -module-cache-path tmp/swift-cache scripts/ocr_pdf.swift -o tmp/ocr_pdf
import Foundation
import CoreGraphics
import Vision

guard CommandLine.arguments.count == 3 else {
    fputs("Usage: ocr_pdf input.pdf output.jsonl\n", stderr)
    exit(2)
}
let input = URL(fileURLWithPath: CommandLine.arguments[1])
let output = URL(fileURLWithPath: CommandLine.arguments[2])
guard let document = CGPDFDocument(input as CFURL) else { fatalError("Cannot open PDF") }
FileManager.default.createFile(atPath: output.path, contents: nil)
let handle = try FileHandle(forWritingTo: output)
defer { try? handle.close() }

let edge = Double(ProcessInfo.processInfo.environment["BMW_OCR_EDGE"] ?? "4000") ?? 4000
let selectedPage = Int(ProcessInfo.processInfo.environment["BMW_OCR_PAGE"] ?? "")
let pageNumbers = selectedPage.map { [$0] } ?? Array(1...document.numberOfPages)
for number in pageNumbers {
    try autoreleasepool {
        guard let page = document.page(at: number) else { fatalError("Missing page") }
        let rect = page.getBoxRect(.mediaBox)
        let scale = edge / max(rect.width, rect.height)
        let width = Int(rect.width * scale), height = Int(rect.height * scale)
        guard let ctx = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                  bytesPerRow: width * 4, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { fatalError("Context") }
        ctx.setFillColor(CGColor(gray: 1, alpha: 1))
        ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
        ctx.scaleBy(x: scale, y: scale)
        ctx.drawPDFPage(page)
        guard let image = ctx.makeImage() else { fatalError("Image") }
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.recognitionLanguages = ["en-US"]
        request.usesLanguageCorrection = true
        request.minimumTextHeight = 0.001
        let handler = VNImageRequestHandler(cgImage: image, options: [:])
        try handler.perform([request])
        let observations = request.results ?? []
        let entries: [[String: Any]] = observations.compactMap { observation in
            guard let candidate = observation.topCandidates(1).first else { return nil }
            let b = observation.boundingBox
            return ["text": candidate.string, "confidence": candidate.confidence,
                    "x": b.minX, "y": b.minY, "width": b.width, "height": b.height]
        }
        let record: [String: Any] = ["pdf_page": number, "observations": entries,
                                   "engine": "Apple Vision accurate en-US", "image_long_edge": Int(edge)]
        var data = try JSONSerialization.data(withJSONObject: record, options: [.sortedKeys])
        data.append(10)
        try handle.write(contentsOf: data)
        fputs("\(input.lastPathComponent) page \(number)/\(document.numberOfPages): \(entries.count) regions\n", stderr)
    }
}
