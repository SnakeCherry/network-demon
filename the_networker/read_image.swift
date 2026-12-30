import Foundation
import Vision

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
let handler = VNImageRequestHandler(data: FileHandle.standardInput.readDataToEndOfFile())
try handler.perform([request])
for observation in request.results ?? [] {
    if let match = observation.topCandidates(1).first { print(match.string) }
}
