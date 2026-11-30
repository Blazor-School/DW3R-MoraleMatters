using Microsoft.Extensions.Logging.Abstractions;
using MoraleMattersUI.Forms;
using MoraleMattersUI.Services;
using System.ComponentModel.DataAnnotations;
using System.Globalization;

int assertions = 0;
void Check(bool condition, string message)
{
    assertions++;
    if (!condition) throw new Exception(message);
}

CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("de-DE");
var guardProperties = typeof(ModSettingForm).GetProperties().Where(property => property.Name.StartsWith("GuardPressure", StringComparison.Ordinal)).ToArray();
var goreProperties = typeof(ModSettingForm).GetProperties().Where(property => property.Name.StartsWith("Gore", StringComparison.Ordinal)).ToArray();
Check(guardProperties.Length == 21, "All guard settings are represented.");
Check(goreProperties.Length == 18, "All gore settings are represented.");
var properties = guardProperties.Concat(goreProperties).ToArray();
var service = new ModService(new VelopackLogger(NullLogger<VelopackLogger>.Instance));
string folder = Path.Combine(Path.GetTempPath(), "MoraleMatters-guard-settings-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(folder);
try
{
    var defaults = new ModSettingForm();
    string root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../"));
    var shipped = new ModSettingForm();
    shipped.LoadModSettings(root);
    foreach (var property in properties) Check(Equals(property.GetValue(shipped), property.GetValue(defaults)), property.Name + " shipped default");
    var custom = new ModSettingForm { GoreEnabled = true, GoreGroundSplatter = false, GoreWallSplatter = false, GoreBloodPools = false, GoreBloodIntensity = 1.5, GoreMaxActiveDecals = 48, GoreParticleQuality = 3 };
    foreach (var property in guardProperties)
    {
        if (property.PropertyType == typeof(bool)) property.SetValue(custom, false);
        else if (property.PropertyType == typeof(int)) property.SetValue(custom, 5);
        else property.SetValue(custom, 2.5);
    }
    await service.SaveModSettingsAsync(folder, custom);
    string ini = await File.ReadAllTextAsync(Path.Combine(folder, "MoraleMatters.ini"));
    Check(ini.Contains("[GuardPressure]"), "Guard section saved");
    Check(ini.Contains("[Gore]") && ini.Contains("MaxActiveDecals=48") && ini.Contains("ParticleQuality=3") && ini.Contains("BloodIntensity=1.5"), "Blood controls saved");
    Check(ini.Contains("OpeningSeconds=2.5") && !ini.Contains("OpeningSeconds=2,5"), "Invariant decimals");
    var loaded = new ModSettingForm();
    loaded.LoadModSettings(folder);
    foreach (var property in properties) Check(Equals(property.GetValue(custom), property.GetValue(loaded)), property.Name + " round trip");
    foreach (var property in properties.Where(property => property.PropertyType != typeof(bool)))
    {
        var range = (RangeAttribute)Attribute.GetCustomAttribute(property, typeof(RangeAttribute))!;
        foreach (bool upper in new[] { false, true })
        {
            var invalid = new ModSettingForm();
            double value = Convert.ToDouble(upper ? range.Maximum : range.Minimum, CultureInfo.InvariantCulture) + (upper ? 1 : -1);
            object converted = property.PropertyType == typeof(int) ? (object)(int)value : value;
            property.SetValue(invalid, converted);
            var errors = new List<ValidationResult>();
            Check(!Validator.TryValidateObject(invalid, new ValidationContext(invalid), errors, true) && errors.Any(error => error.MemberNames.Contains(property.Name)), property.Name + " bounds");
        }
    }
    await File.WriteAllTextAsync(Path.Combine(folder, "MoraleMatters.ini"), "[General]\nEnabled=1\n");
    loaded = new ModSettingForm();
    loaded.LoadModSettings(folder);
    foreach (var property in properties) Check(Equals(property.GetValue(defaults), property.GetValue(loaded)), property.Name + " old INI fallback");
    await File.WriteAllTextAsync(Path.Combine(folder, "MoraleMatters.ini"), "[Gore]\nEnabled=1\nGroundSplatter=0\nFlyingParts=1\n");
    loaded = new ModSettingForm();
    loaded.LoadModSettings(folder);
    Check(loaded.GoreEnabled && !loaded.GoreGroundSplatter && loaded.GoreParticleQuality == 2 && loaded.GoreMaxActiveDecals == 56, "Existing gore INIs keep their switches and use the new defaults");
    var gameFolder = new GameFolderForm { GamePath = folder };
    Check(!Validator.TryValidateObject(gameFolder, new ValidationContext(gameFolder), null, true), "A folder without a game executable is rejected");
    File.WriteAllText(Path.Combine(folder, "DW3CE_RE-Win64-Shipping.tnk.exe"), "");
    Check(!Validator.TryValidateObject(gameFolder, new ValidationContext(gameFolder), null, true), "The UI game folder requires the standard executable name");
    string executable = Path.Combine(folder, "DW3CE_RE-Win64-Shipping.exe");
    File.WriteAllText(executable, "");
    Check(Validator.TryValidateObject(gameFolder, new ValidationContext(gameFolder), null, true), "A folder containing the standard executable is accepted");
    Check(await service.GetLocalModVersionAsync(Path.Combine(root, "package/DW3CE_RE/Binaries/Win64")) == "2.0.0", "Packaged ASI recognized as 2.0.0");
    Console.WriteLine($"Guard pressure and gore UI settings: {assertions} assertions passed.");
}
finally
{
    Directory.Delete(folder, recursive: true);
}
