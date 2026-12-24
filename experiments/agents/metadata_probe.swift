import Foundation
@testable import CoveMail

@main
struct SyntheticMCPProbe {
    private static let toolNames = [
        "list_accounts",
        "list_mailboxes",
        "list_messages",
        "get_message_metadata"
    ]

    static func main() async throws {
        let fixture = await MCPTestFixture.make(namespace: "synthetic-probe")
        let metadataGrant = PermissionGrantModel(
            capability: .readMetadata,
            scope: .account(fixture.account.id)
        )
        let router = fixture.router(
            grants: [metadataGrant],
            enabledTools: Set(toolNames),
            defersAfterResponseWork: false
        )
        let server = MCPJSONRPCServer(router: router)
        let session = MCPSessionContext(id: "synthetic-probe", protocolVersion: "2025-06-18")

        while let line = readLine() {
            guard line.utf8.count <= 65_536 else { throw ProbeError.invalidEnvelope }
            guard let request = try JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any],
                  let method = request["method"] as? String else { throw ProbeError.invalidEnvelope }
            if request["id"] == nil { continue }
            guard ["initialize","tools/list","tools/call","ping"].contains(method) else { throw ProbeError.invalidEnvelope }
            if method == "tools/call" {
                guard let args = request["params"] as? [String: Any],
                      let name = args["name"] as? String, toolNames.contains(name) else { throw ProbeError.invalidEnvelope }
            }
            let response = await server.processLineWithCompletion(line,session:session)
            let c = await fixture.probe.counts()
            guard c.bodies == 0, c.actions == 0, c.sends == 0, c.uploads == 0, c.deletes == 0 else {
                throw ProbeError.provider
            }
            do {
                try await response.finalGate?()
                guard response.data.count <= 1_048_576 else { throw ProbeError.invalidEnvelope }
                try FileHandle.standardOutput.write(contentsOf: response.data + Data([10]))
            } catch {
                await response.release?()
                await response.afterResponse?()
                throw error
            }
            await response.release?()
            await response.afterResponse?()
        }
    }
}
private enum ProbeError: Error { case invalidEnvelope, provider }
