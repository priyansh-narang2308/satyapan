// Usage: swift export_pdf.swift <process id of a Keynote> <file.pdf>. Exports the deck open in that copy, and no other.
import Foundation

func code(_ s: String) -> FourCharCode { s.utf8.reduce(0) { $0 << 8 + FourCharCode($1) } }
let pid = pid_t(CommandLine.arguments[1])!, out = URL(fileURLWithPath: CommandLine.arguments[2])
let first = NSAppleEventDescriptor.record()     // "document 1"
first.setDescriptor(.init(typeCode: code("docu")), forKeyword: code("want"))
first.setDescriptor(.init(enumCode: code("indx")), forKeyword: code("form"))
first.setDescriptor(.init(int32: 1), forKeyword: code("seld"))
first.setDescriptor(.null(), forKeyword: code("from"))
let best = NSAppleEventDescriptor.record()
best.setDescriptor(.init(enumCode: code("KnP2")), forKeyword: code("KxPI"))
let e = NSAppleEventDescriptor(eventClass: code("Knst"), eventID: code("expo"), targetDescriptor: .init(processIdentifier: pid),
                               returnID: -1, transactionID: 0)
e.setParam(first.coerce(toDescriptorType: code("obj "))!, forKeyword: code("----"))
e.setParam(.init(fileURL: out), forKeyword: code("kfil"))
e.setParam(.init(enumCode: code("Kpdf")), forKeyword: code("exft"))
e.setParam(best, forKeyword: code("expr"))
var last = "no answer"
for _ in 0..<20 {     // until the deck has opened
    do {
        let r = try e.sendEvent(options: .waitForReply, timeout: 40)
        if let n = r.paramDescriptor(forKeyword: code("errn"))?.int32Value, n != 0 {
            last = "\(n) " + (r.paramDescriptor(forKeyword: code("errs"))?.stringValue ?? "")
        } else { print("exported"); exit(0) }
    } catch { last = "\(error)" }
    sleep(1)
}
print("Keynote did not export the deck:", last); exit(1)
