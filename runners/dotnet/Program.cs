using System.Text.Json;
using AgentGovernance.Policy;

var input = JsonSerializer.Deserialize<Baseline[]>(Console.In.ReadToEnd(),
    new JsonSerializerOptions(JsonSerializerDefaults.Web))
    ?? throw new InvalidDataException("Missing baseline batch");

var results = input.Select(row =>
{
    var engine = new PolicyEngine
    {
        ConflictStrategy = row.Strategy switch
        {
            "priority_first_match" => ConflictResolutionStrategy.PriorityFirstMatch,
            "deny_overrides" => ConflictResolutionStrategy.DenyOverrides,
            "allow_overrides" => ConflictResolutionStrategy.AllowOverrides,
            "most_specific_wins" => ConflictResolutionStrategy.MostSpecificWins,
            _ => throw new InvalidDataException($"Unknown strategy for {row.Id}")
        }
    };
    foreach (var yaml in row.Policies) engine.LoadYaml(yaml);
    var context = new Dictionary<string, object>
    {
        ["action"] = new Dictionary<string, object> { ["type"] = row.Request }
    };
    var result = engine.Evaluate("did:agentmesh:sample", context);
    return new
    {
        id = row.Id,
        action = result.Action,
        allowed = result.Allowed,
        matched_rule = result.MatchedRule
    };
}).ToArray();
Console.Write(JsonSerializer.Serialize(results));

internal sealed record Baseline(string Id, string Strategy, string Request, string[] Policies);
