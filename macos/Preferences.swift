// Exchange typed property lists with the installer. Only touch the requested keys.
import Foundation

let data = FileHandle.standardInput.readDataToEndOfFile()
let request = try PropertyListSerialization.propertyList(from: data, format: nil) as! [String: [String: Any]]
var result = [String: Any]()
for (name, fields) in request {
    let domain = name == "NSGlobalDomain" ? kCFPreferencesAnyApplication : name as CFString
    let user = kCFPreferencesCurrentUser
    let host = kCFPreferencesAnyHost
    if CommandLine.arguments[1] == "read" {
        let keys = fields["keys"] as! [String]
        result[name] = CFPreferencesCopyMultiple(keys as CFArray, domain, user, host) as? [String: Any] ?? [:]
    } else if CommandLine.arguments[1] == "write" {
        let values = fields["set"] as! [String: Any]
        let remove = fields["remove"] as! [String]
        CFPreferencesSetMultiple(values as CFDictionary, remove as CFArray, domain, user, host)
        if !CFPreferencesSynchronize(domain, user, host) {
            FileHandle.standardError.write(Data("Could not synchronize \(name)\n".utf8))
            exit(1)
        }
    } else {
        exit(2)
    }
}
let output = try PropertyListSerialization.data(fromPropertyList: result, format: .binary, options: 0)
FileHandle.standardOutput.write(output)
