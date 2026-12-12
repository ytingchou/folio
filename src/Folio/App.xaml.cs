using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
namespace Folio;
public partial class App : Application {
 protected override void OnStartup(StartupEventArgs e) {
  if (e.Args.Contains("--software-rendering")) RenderOptions.ProcessRenderMode = RenderMode.SoftwareOnly;
  base.OnStartup(e);
 }
}
