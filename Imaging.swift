// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import CoreGraphics

enum CorrectionError: Error { case darkPaper }

private func canvas(_ w: Int, _ h: Int) throws -> CGContext {
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
                              bytesPerRow: w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { throw Failure.image }
    ctx.setFillColor(CGColor(gray: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    return ctx
}

private func pixels(_ image: CGImage, width: Int, height: Int) throws -> [UInt8] {
    let ctx = try canvas(width, height)
    ctx.interpolationQuality = .high
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
    guard let data = ctx.data else { throw Failure.image }
    return Array(UnsafeBufferPointer(start: data.assumingMemoryBound(to: UInt8.self), count: width * height * 4))
}

// Restrict blank detection to known A4 sensor widths. Keep uncertain sides.
func looksBlank(_ image: CGImage) throws -> Bool {
    guard [2480, 2464].contains(image.width), image.height == 3508 else { return false }
    let w = image.width / 4, h = image.height / 4
    let rgb = try pixels(image, width: w, height: h)
    var sum = 0
    for i in stride(from: 0, to: rgb.count, by: 4) {
        if min(rgb[i], rgb[i+1], rgb[i+2]) < 160 { return false }
        sum += Int(rgb[i]) + Int(rgb[i+1]) + Int(rgb[i+2])
    }
    guard sum >= 235 * 3 * w * h else { return false }
    for delta in [2, 2*w, 4, 4*w] {
        for channel in 0..<3 {
            var marks = 0
            for p in delta..<(w*h-delta) {
                let i = p*4 + channel
                if rgb[i] > 243 || (delta < w && (p%w < delta || p%w >= w-delta)) { continue }
                if Int(min(rgb[i-4*delta], rgb[i+4*delta])) - Int(rgb[i]) >= 12 {
                    marks += 1
                    if marks >= 12 { return false }
                }
            }
        }
    }
    return true
}

func inspect(_ urls: [URL]) -> Batch {
    var blanks = Set<URL>()
    for url in urls {
        autoreleasepool {
            if (try? looksBlank(raster(url))) == true { blanks.insert(url) }
        }
    }
    return Batch(urls, blanks: blanks)
}

func luminance(_ red: UInt8, _ green: UInt8, _ blue: UInt8) -> Int {
    let r = 30 * Int(red)
    let g = 59 * Int(green)
    let b = 11 * Int(blue)
    return r + g + b
}

// Project ink onto rows and accept a tilt only when alignment improves by over 5%.
func tilt(_ image: CGImage) throws -> Double {
    let scale = min(1, 720 / Double(image.width), 960 / Double(image.height))
    let w = max(1, Int(Double(image.width)*scale)), h = max(1, Int(Double(image.height)*scale))
    let rgb = try pixels(image, width: w, height: h)
    var ink = [(Double, Double)]()
    for i in stride(from: 0, to: rgb.count, by: 4) {
        if luminance(rgb[i], rgb[i+1], rgb[i+2]) < 14500 {
            ink.append((Double(i/4 % w), Double(i/4 / w)))
        }
    }
    if ink.isEmpty { return 0 }
    func score(_ n: Int) -> Double {
        let angle = Double(n) * .pi / 1800
        let c = cos(angle), s = sin(angle)
        var rows = [Int](repeating: 0, count: h + 2*w + 2)
        for (x, y) in ink { rows[Int((y*c - x*s).rounded()) + w] += 1 }
        return Double(rows.reduce(0) { $0 + $1*$1 })
    }
    let base = score(0)
    var best = 0, peak = base
    func consider(_ n: Int) {
        let value = score(n)
        if value > peak { peak = value; best = n }
    }
    for n in stride(from: -40, through: 40, by: 5) { consider(n) }
    for n in (best-4)...(best+4) { consider(n) }
    return abs(best) <= 40 && peak > base*1.05 ? Double(best)/10 : 0
}

func correct(_ image: CGImage, turns: Int, options: Options) throws -> CGImage {
    let w = image.width, h = image.height
    var source = image
    if options.balance || options.grey {
        let ctx = try canvas(w, h)
        ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        guard let data = ctx.data else { throw Failure.image }
        let p = data.assumingMemoryBound(to: UInt8.self)
        if options.balance {
            for channel in 0..<3 {
                var hist = [Int](repeating: 0, count: 256)
                for i in stride(from: channel, to: w*h*4, by: 4) { hist[Int(p[i])] += 1 }
                var white = 255, total = hist[255]
                while total*10 < w*h { white -= 1; total += hist[white] }
                guard white >= 180 else { throw CorrectionError.darkPaper }
                let lut = (0...255).map { UInt8(clamping: ($0*245 + white/2)/white) }
                for i in stride(from: channel, to: w*h*4, by: 4) { p[i] = lut[Int(p[i])] }
            }
        }
        if options.grey {
            for i in stride(from: 0, to: w*h*4, by: 4) {
                let v = UInt8((luminance(p[i], p[i+1], p[i+2]) + 50)/100)
                p[i] = v
                p[i+1] = v
                p[i+2] = v
            }
        }
        guard let copy = ctx.makeImage() else { throw Failure.image }
        source = copy
    }
    let correction = options.deskew ? try tilt(source) : 0
    if turns == 0 && correction == 0 { return source }
    let angle = (correction - Double(turns)*90) * .pi / 180
    let c = abs(cos(angle)), s = abs(sin(angle))
    let width = Int(ceil(Double(w)*c + Double(h)*s - 1e-8))
    let height = Int(ceil(Double(h)*c + Double(w)*s - 1e-8))
    let ctx = try canvas(width, height)
    ctx.translateBy(x: CGFloat(width)/2, y: CGFloat(height)/2)
    ctx.rotate(by: angle)
    ctx.interpolationQuality = correction == 0 ? .none : .high
    ctx.draw(source, in: CGRect(x: -CGFloat(w)/2, y: -CGFloat(h)/2, width: CGFloat(w), height: CGFloat(h)))
    guard let result = ctx.makeImage() else { throw Failure.image }
    return result
}

func prepared(_ side: Side, _ options: Options) throws -> CGImage {
    try correct(raster(side.id), turns: side.turns, options: options)
}
