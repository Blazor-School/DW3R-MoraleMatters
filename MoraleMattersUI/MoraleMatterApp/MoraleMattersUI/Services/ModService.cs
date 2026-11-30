using MoraleMattersUI.Forms;
using Roar.DependencyInjection;
using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using Velopack;
using Velopack.Sources;

namespace MoraleMattersUI.Services;

[ScopedService]
public class ModService(VelopackLogger VelopackLogger)
{
    private Dictionary<string, string> _versionByHashData { get; set; } = new()
    {
        ["52AA3B8550ACE9323F9BC86CFDB1303923229398EAF20B4567358621DF59070E"] = "1.0.0",
        ["61197B2EFD59DD87C8464C63E7BA540B96156FCBC02D210AE66F0A35224A0190"] = "1.0.1",
        ["26FA725C5D86066BA1DDA8439F72A5F0A020536CA9E4E0665BF2F1C7EC1FF987"] = "1.0.2",
        ["E0813C70A1C03152E1390BA0CF8948796068EA1CE5D97BD8CC378C8C7C02B851"] = "1.1.0",
        ["0FFE48E1125FC05B4F72E3112F7045FEB6FC1A8724579995E91EF16AB658191D"] = "1.2.0",
        ["9FBAC6971331040B4224EAD8AFEDB6E245CDC42F6C83572626F86FF49E3E45F0"] = "1.3.0",
        ["27FE4941F57B6127FF00D57487EF6D121C1E6511C3956E0E3EF0B55BA052D864"] = "1.4.0",
        ["ACA5B2C33699DAD670D4428197CEB07BF8C6950705CE1A16C2CD893F8A87A5C6"] = "1.5.0",
        ["BD385C84D631510CD424F0B3681FC24D31EE2F37469E2644E28EF9182ECF0B51"] = "1.6.0",
        ["1115DDD3E9883DD2B454618A8CDDAEED734AFE05F86FE089DC9A619C39D7F410"] = "1.7.0",
        ["4E1D5AB73A04C624070E567866767C8DD50B9DFA62C6884812B43D98B4F20F34"] = "1.7.1",
        ["4F8B43A40ECA3DB75474FDBF1E3F75BF163DEA7BC8FEB65710D9211066109253"] = "1.7.2",
        ["61E89BFFF77A211A36DC7A4C753C2E4C713FBAC815C21A023C16B369A32C2FA7"] = "1.7.3",
        ["58396C9A8C7BF2325C3C52B91217D7D1DDD79CB6FCD7911EB1A66EBF7BF3FC98"] = "1.8.0",
        ["6EE18A5DE33FFD9ACA64408B56E8C0E37AC8C20CD76395231EF7EE711885B419"] = "1.8.1",
        ["7F8765D3461991A086E6341541CFDBD8C0F09C4115EBA4B16D2C8B982D33BE37"] = "1.8.2",
        ["F54313515EA082C811C0D353D5BA03086FBCEF13707FD09ABD6D2ED78CC37D0D"] = "1.9.0",
        ["37FD748220790A44603CA0677181B46352A10B20E8491CB3D40BC78189C46B77"] = "2.0.0",
        ["4B26596AA88260558EDF8EC93D1397EEE246C08DC05D1A21B0C6AD511FF29A80"] = "2.0.0",
        ["46BBC0A8AAF5E8A80AFEDF28EBA6277D31D1222502A912AB82C04329C69C3325"] = "2.0.0",
        ["536BC5DE19229BCB795288B8F5CF9DBB4EA43BA7AA05AA8ABCFAF6858620A181"] = "2.0.0"
    };

    private const string _appId = "MoraleMatters";
    private const string _channel = "mod";

    public async Task<string> GetLocalModVersionAsync(string gamePath)
    {
        string asiFilePath = Path.Combine(gamePath, "MoraleMatters.asi");

        if (!File.Exists(asiFilePath))
        {
            return "";
        }
        else
        {
            await using var stream = new FileStream(asiFilePath, FileMode.Open);
            byte[] hash = await SHA256.HashDataAsync(stream);
            string currentHash = Convert.ToHexString(hash);

            return _versionByHashData.TryGetValue(currentHash, out string? version) ? version : "";
        }
    }

    public async Task<List<VelopackAsset>> GetModReleasesAsync()
    {
        var source = GetGithubSource();
        var feed = await source.GetReleaseFeed(VelopackLogger, _appId, _channel);

        var releases = feed.Assets
            .OrderByDescending(asset => asset.Version)
            .ToList();

        return releases;
    }

    public async Task InstallModAsync(string gamePath, VelopackAsset release)
    {
        string tempFolder = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tempFolder);
        string archivePath = Path.Combine(tempFolder, "mod.zip");
        var source = GetGithubSource();
        await source.DownloadReleaseEntry(VelopackLogger, release, archivePath, _ => { }, CancellationToken.None);
        ZipFile.ExtractToDirectory(archivePath, tempFolder);
        string sourceFolder = Path.GetDirectoryName(Directory.EnumerateFiles(tempFolder, "MoraleMatters.asi", SearchOption.AllDirectories).First())!;

        foreach (string sourceFile in Directory.EnumerateFiles(sourceFolder, "*", SearchOption.AllDirectories))
        {
            string destinationFile = Path.Combine(gamePath, Path.GetRelativePath(sourceFolder, sourceFile));
            Directory.CreateDirectory(Path.GetDirectoryName(destinationFile)!);
            File.Copy(sourceFile, destinationFile, overwrite: true);
        }

        string sourcePaks = Path.GetFullPath(Path.Combine(sourceFolder, "..", "..", "Content", "Paks"));
        string gamePaks = Path.GetFullPath(Path.Combine(gamePath, "..", "..", "Content", "Paks"));
        if (Directory.Exists(sourcePaks))
        {
            Directory.CreateDirectory(gamePaks);
            foreach (string sourceFile in Directory.EnumerateFiles(sourcePaks, "MoraleStationary_P.*"))
            {
                File.Copy(sourceFile, Path.Combine(gamePaks, Path.GetFileName(sourceFile)), overwrite: true);
            }
        }

        Directory.Delete(tempFolder, recursive: true);
    }

    public async Task SaveModSettingsAsync(string gamePath, ModSettingForm settings)
    {
        string[] sections = ["General", "Gore", "OffscreenKillRewards", "Offscreen", "Reinforcements", "SurpriseForces", "Drops", "WeaponFusion", "Archers", "EnemyProximity", "GuardPressure", "Behavior", "Support", "Casualties", "Combat", "HUD", "Battlefield", "Rescue", "Report"];
        var groups = typeof(ModSettingForm).GetProperties().GroupBy(property => sections.First(section => property.Name.StartsWith(section, StringComparison.Ordinal)));
        var content = new StringBuilder();

        foreach (var group in groups)
        {
            content.AppendLine($"[{group.Key}]");

            foreach (var property in group)
            {
                object? value = property.GetValue(settings);
                string? text = value is bool enabled ? (enabled ? "1" : "0") : Convert.ToString(value, CultureInfo.InvariantCulture);
                content.AppendLine($"{property.Name[group.Key.Length..]}={text}");
            }

            content.AppendLine();
        }

        await File.WriteAllTextAsync(Path.Combine(gamePath, "MoraleMatters.ini"), content.ToString());
    }

    private GithubSource GetGithubSource() => new("https://github.com/Blazor-School/DW3R-MoraleMatters", "", false);
}
