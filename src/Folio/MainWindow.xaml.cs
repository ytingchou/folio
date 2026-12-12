using System.IO;
using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Documents;
using System.Windows.Media;
using Microsoft.Win32;
using Microsoft.VisualBasic;
using Microsoft.VisualBasic.FileIO;
using FileSystem = Microsoft.VisualBasic.FileIO.FileSystem;
namespace Folio;
public partial class MainWindow : Window {
 Session state; bool updating; int generation; CancellationTokenSource? cancellation; List<Entry> entries=[]; string? filter; string[] clipboard=[]; bool cutting;
 Workspace W=>state.Workspaces[state.ActiveWorkspace]; FileTab T=>W.Tabs.FirstOrDefault(t=>t.Id==W.ActiveTab)??W.Tabs[0];
 record Entry(string Path,string Name,string Type,string Size,string Modified,bool Folder);
 public MainWindow(){InitializeComponent();state=Store.Load(out var notice);state.Validate();Drives.ItemsSource=DriveInfo.GetDrives().Select(d=>d.Name).ToList();Render();Status.Text=notice;}
 void Fail(Exception e)=>Status.Text=e.Message;
 void Save(){try{Store.Save(Store.PathName,state);}catch(Exception e){Fail(e);}}
 void Change(Action action){try{action();state.Validate();Save();Render();}catch(Exception e){Fail(e);}}
 void Render(){
  updating=true;Workspaces.ItemsSource=null;Workspaces.ItemsSource=state.Workspaces;Workspaces.SelectedIndex=state.ActiveWorkspace;
  Bookmarks.ItemsSource=null;Bookmarks.ItemsSource=state.Bookmarks;Quick.ItemsSource=null;Quick.ItemsSource=state.Quick;
  GroupFilter.ItemsSource=null;GroupFilter.ItemsSource=new[]{new Group{Id="",Name="All tabs"}}.Concat(W.Groups).ToList();GroupFilter.SelectedValuePath="Id";GroupFilter.SelectedValue=filter??"";
  if(filter!=null&&!W.Groups.Any(g=>g.Id==filter)){filter=null;GroupFilter.SelectedIndex=0;}
  var visible=W.Tabs.Where(t=>filter==null||t.GroupId==filter).ToList();
  if(!visible.Contains(T)){filter=null;GroupFilter.SelectedIndex=0;visible=W.Tabs;}
  Tabs.ItemsSource=null;Tabs.ItemsSource=visible;Tabs.SelectedItem=T;Address.Text=T.Path;Search.Text="";updating=false;LoadFiles();
 }
 async void LoadFiles(){
  var ticket=++generation; cancellation?.Cancel();var token=(cancellation=new()).Token;var path=T.Path;
  entries=[];Files.ItemsSource=null;PreviewTitle.Text="Select a file";Preview.Document=new FlowDocument();Status.Text="Loading…";
  try{
   var list=await Task.Run(()=>{var result=new List<Entry>();foreach(var p in Directory.EnumerateFileSystemEntries(path)){token.ThrowIfCancellationRequested();try{var a=File.GetAttributes(p);bool folder=a.HasFlag(FileAttributes.Directory);var name=System.IO.Path.GetFileName(p);result.Add(new(p,(folder?"📁  ":"     ")+name,folder?"Folder":System.IO.Path.GetExtension(p),folder?"":FormatSize(new FileInfo(p).Length),File.GetLastWriteTime(p).ToString("yyyy-MM-dd HH:mm"),folder));}catch(IOException){}catch(UnauthorizedAccessException){}}return result.OrderByDescending(e=>e.Folder).ThenBy(e=>e.Name,StringComparer.CurrentCultureIgnoreCase).ToList();},token);
   if(ticket!=generation)return;entries=list;ApplyFilter();
  }catch(OperationCanceledException){}catch(Exception e){if(ticket==generation)Fail(e);}
 }
 static string FormatSize(long n)=>n<1024?$"{n} B":n<1048576?$"{n/1024.0:F1} KB":$"{n/1048576.0:F1} MB";
 void ApplyFilter(){if(updating)return;var q=Search.Text;var result=entries.Where(e=>e.Name.Contains(q,StringComparison.OrdinalIgnoreCase)).ToList();Files.ItemsSource=result;Status.Text=$"{result.Count:N0} items • {T.Path}";}
 void SearchChanged(object s,TextChangedEventArgs e){if(state!=null&&!updating)ApplyFilter();}
 void Navigate(string p){try{p=System.IO.Path.GetFullPath(Environment.ExpandEnvironmentVariables(p.Trim().Trim('"')));if(!Directory.Exists(p))throw new IOException("Folder unavailable: "+p);if(T.Path==p)return;Change(()=>{T.Back.Add(T.Path);if(T.Back.Count>100)T.Back.RemoveAt(0);T.Forward.Clear();T.Path=p;});}catch(Exception e){Fail(e);}}
 void Go(object s,RoutedEventArgs e)=>Navigate(Address.Text);
 void AddressKey(object s,KeyEventArgs e){if(e.Key==Key.Enter){Navigate(Address.Text);e.Handled=true;}}
 void Back(object s,RoutedEventArgs e){if(T.Back.Count>0)Change(()=>{T.Forward.Add(T.Path);T.Path=T.Back[^1];T.Back.RemoveAt(T.Back.Count-1);});}
 void Forward(object s,RoutedEventArgs e){if(T.Forward.Count>0)Change(()=>{T.Back.Add(T.Path);T.Path=T.Forward[^1];T.Forward.RemoveAt(T.Forward.Count-1);});}
 void Up(object s,RoutedEventArgs e){try{var p=Directory.GetParent(T.Path);if(p!=null)Navigate(p.FullName);}catch(Exception ex){Fail(ex);}}
 void Refresh(object s,RoutedEventArgs e)=>LoadFiles();
 static string Ask(string prompt,string value="")=>Interaction.InputBox(prompt,"Folio",value).Trim();
 void NewWorkspace(object s,RoutedEventArgs e){var n=Ask("Workspace name");if(n!="")Change(()=>{state.Workspaces.Add(new(){Name=n,Tabs=[new(){Path=Session.Home}]});state.ActiveWorkspace=state.Workspaces.Count-1;filter=null;});}
 void RenameWorkspace(object s,RoutedEventArgs e){var n=Ask("Workspace name",W.Name);if(n!="")Change(()=>W.Name=n);}
 void RemoveWorkspace(object s,RoutedEventArgs e){if(state.Workspaces.Count>1&&Confirm("Remove workspace and its tabs? Your files are not affected."))Change(()=>{state.Workspaces.RemoveAt(state.ActiveWorkspace);state.ActiveWorkspace=0;filter=null;});}
 void SwitchWorkspace(object s,SelectionChangedEventArgs e){if(!updating&&Workspaces.SelectedIndex>=0)Change(()=>{state.ActiveWorkspace=Workspaces.SelectedIndex;filter=null;});}
 void NewTab(object s,RoutedEventArgs e)=>Change(()=>{var t=new FileTab{Path=T.Path,GroupId=filter};W.Tabs.Add(t);W.ActiveTab=t.Id;});
 void CloseTab(object s,RoutedEventArgs e){if(W.Tabs.Count>1)Change(()=>{W.Tabs.Remove(T);W.ActiveTab=W.Tabs.Last().Id;filter=null;});}
 void SwitchTab(object s,SelectionChangedEventArgs e){if(!updating&&Tabs.SelectedItem is FileTab t)Change(()=>W.ActiveTab=t.Id);}
 void NewGroup(object s,RoutedEventArgs e){var n=Ask("Group name");if(n!="")Change(()=>{var g=new Group{Name=n};W.Groups.Add(g);T.GroupId=g.Id;filter=g.Id;});}
 void AssignGroup(object s,RoutedEventArgs e){var n=Ask("Enter group number (0 = ungroup):\n"+string.Join("\n",W.Groups.Select((g,i)=>$"{i+1}. {g.Name}")));if(int.TryParse(n,out int i)&&i>=0&&i<=W.Groups.Count)Change(()=>{T.GroupId=i==0?null:W.Groups[i-1].Id;filter=null;});}
 void ManageGroup(object s,RoutedEventArgs e){if(GroupFilter.SelectedItem is not Group g||g.Id==""){Status.Text="Choose a group first";return;}var n=Ask("Rename group, or type /remove to ungroup its tabs",g.Name);if(n=="/remove"&&Confirm("Remove group? Tabs remain."))Change(()=>{W.Groups.Remove(g);W.Tabs.ForEach(t=>{if(t.GroupId==g.Id)t.GroupId=null;});filter=null;});else if(n!=""&&n!="/remove")Change(()=>g.Name=n);}
 void FilterGroup(object s,SelectionChangedEventArgs e){if(updating||GroupFilter.SelectedItem is not Group g)return;filter=g.Id==""?null:g.Id;var t=W.Tabs.FirstOrDefault(t=>filter==null||filter==t.GroupId);if(t==null){filter=null;Status.Text="Group has no tabs";}else Change(()=>W.ActiveTab=t.Id);}
 void AddLocation(List<Location> list){var name=Ask("Location name",T.Label);if(name=="")return;var path=Ask("Folder path",T.Path);if(path!="")Change(()=>list.Add(new(){Name=name,Path=path}));}
 void EditLocation(Location? l){if(l==null)return;var n=Ask("Name",l.Name);if(n=="")return;var p=Ask("Path",l.Path);if(p!="")Change(()=>{l.Name=n;l.Path=p;});}
 void RemoveLocation(List<Location> list,Location? l){if(l!=null)Change(()=>list.Remove(l));}
 void AddBookmark(object s,RoutedEventArgs e)=>AddLocation(state.Bookmarks);
 void AddQuick(object s,RoutedEventArgs e)=>AddLocation(state.Quick);
 void EditBookmark(object s,RoutedEventArgs e)=>EditLocation(Bookmarks.SelectedItem as Location);
 void EditQuick(object s,RoutedEventArgs e)=>EditLocation(Quick.SelectedItem as Location);
 void RemoveBookmark(object s,RoutedEventArgs e)=>RemoveLocation(state.Bookmarks,Bookmarks.SelectedItem as Location);
 void RemoveQuick(object s,RoutedEventArgs e)=>RemoveLocation(state.Quick,Quick.SelectedItem as Location);
 void OpenBookmark(object s,MouseButtonEventArgs e){if(Bookmarks.SelectedItem is Location l)Navigate(l.Path);}
 void OpenQuick(object s,MouseButtonEventArgs e){if(Quick.SelectedItem is Location l)Navigate(l.Path);}
 void OpenDrive(object s,MouseButtonEventArgs e){if(Drives.SelectedItem is string p)Navigate(p);}
 void OpenFile(object s,MouseButtonEventArgs e){if(Files.SelectedItem is Entry f)Open(f);}
 void Open(Entry f){try{if(f.Folder)Navigate(f.Path);else Process.Start(new ProcessStartInfo(f.Path){UseShellExecute=true});}catch(Exception e){Fail(e);}}
 async void SelectFile(object s,SelectionChangedEventArgs e){
  var f=Files.SelectedItem as Entry;PreviewTitle.Text=f==null?"Select a file":System.IO.Path.GetFileName(f.Path);Preview.Document=new FlowDocument();if(f==null||f.Folder)return;
  try{var ext=System.IO.Path.GetExtension(f.Path).ToLowerInvariant();if(ext is not (".md" or ".markdown" or ".txt" or ".json" or ".log"))return;
   var content=await Task.Run(()=>{using var reader=new StreamReader(f.Path);var data=new char[100000];int len=reader.ReadBlock(data,0,data.Length);return new string(data,0,len)+(len==data.Length?"\n[Preview truncated]":"");});
   if(Files.SelectedItem!=f)return;var doc=new FlowDocument{FontFamily=new FontFamily("Segoe UI"),FontSize=14,PagePadding=new Thickness(0)};
   foreach(var line in content.Split('\n')){var val=line.TrimEnd('\r');var p=new Paragraph{Margin=new Thickness(0,3,0,3)};if(ext is ".md" or ".markdown"){int count=val.TakeWhile(c=>c=='#').Count();if(count is >0 and <=6&&val.Length>count&&val[count]==' '){p.FontSize=Math.Max(15,25-count*2);p.FontWeight=FontWeights.Bold;val=val[(count+1)..];}else if(val.StartsWith("- ")||val.StartsWith("* "))val="• "+val[2..];}p.Inlines.Add(new Run(val));doc.Blocks.Add(p);}Preview.Document=doc;
  }catch(Exception ex){if(Files.SelectedItem==f)PreviewTitle.Text=ex.Message;}
 }
 bool Confirm(string text)=>MessageBox.Show(this,text,"Folio",MessageBoxButton.YesNo,MessageBoxImage.Question)==MessageBoxResult.Yes;
 static string SafeName(string n){if(n.IndexOfAny(System.IO.Path.GetInvalidFileNameChars())>=0||n is "." or ".."||string.IsNullOrWhiteSpace(n))throw new IOException("Invalid name");return n;}
 void NewFolder(object s,RoutedEventArgs e){var n=Ask("New folder name");if(n=="")return;try{Directory.CreateDirectory(System.IO.Path.Combine(T.Path,SafeName(n)));LoadFiles();}catch(Exception ex){Fail(ex);}}
 void RenameFile(object s,RoutedEventArgs e){if(Files.SelectedItem is not Entry f)return;var n=Ask("New name",System.IO.Path.GetFileName(f.Path));if(n=="")return;try{var p=System.IO.Path.Combine(T.Path,SafeName(n));if(f.Folder)Directory.Move(f.Path,p);else File.Move(f.Path,p);LoadFiles();}catch(Exception ex){Fail(ex);}}
 void Copy(object s,RoutedEventArgs e){clipboard=Files.SelectedItems.Cast<Entry>().Select(f=>f.Path).ToArray();cutting=false;Status.Text=$"{clipboard.Length} items copied";}
 void Cut(object s,RoutedEventArgs e){Copy(s,e);cutting=true;}
 async void Paste(object s,RoutedEventArgs e){var items=clipboard.ToArray();var target=T.Path;var move=cutting;if(items.Length==0)return;try{await Task.Run(()=>{foreach(var src in items){var dst=System.IO.Path.Combine(target,System.IO.Path.GetFileName(src));if(File.Exists(dst)||Directory.Exists(dst))throw new IOException("Destination exists: "+dst);if(Directory.Exists(src)){if(dst.StartsWith(src.TrimEnd('\\')+"\\",StringComparison.OrdinalIgnoreCase))throw new IOException("Cannot copy a folder into itself.");if(move)FileSystem.MoveDirectory(src,dst);else FileSystem.CopyDirectory(src,dst);}else if(move)File.Move(src,dst);else File.Copy(src,dst);}});if(move)clipboard=[];LoadFiles();}catch(Exception ex){Fail(ex);}}
 void Recycle(object s,RoutedEventArgs e){var items=Files.SelectedItems.Cast<Entry>().ToArray();if(items.Length==0||!Confirm($"Move {items.Length} selected items to Recycle Bin?"))return;try{foreach(var f in items)if(f.Folder)FileSystem.DeleteDirectory(f.Path,UIOption.OnlyErrorDialogs,RecycleOption.SendToRecycleBin);else FileSystem.DeleteFile(f.Path,UIOption.OnlyErrorDialogs,RecycleOption.SendToRecycleBin);LoadFiles();}catch(Exception ex){Fail(ex);}}
 string Scope()=>Ask("Export/import scope: all, workspace, groups, bookmarks, quick","all").ToLowerInvariant();
 void Export(object s,RoutedEventArgs e){var scope=Scope();if(scope is not ("all" or "workspace" or "groups" or "bookmarks" or "quick"))return;var d=new SaveFileDialog{Filter="Folio JSON|*.json",FileName=$"folio-{scope}.json"};if(d.ShowDialog()!=true)return;try{object data=scope switch{"workspace"=>W,"groups"=>new Workspace{Name=W.Name,Groups=W.Groups,Tabs=W.Tabs.Where(t=>t.GroupId!=null).ToList()},"bookmarks"=>state.Bookmarks,"quick"=>state.Quick,_=>state};Store.Save(d.FileName,data);Status.Text="Exported "+scope;}catch(Exception ex){Fail(ex);}}
 void Import(object s,RoutedEventArgs e){var scope=Scope();if(scope is not ("all" or "workspace" or "groups" or "bookmarks" or "quick"))return;var d=new OpenFileDialog{Filter="Folio JSON|*.json"};if(d.ShowDialog()!=true)return;try{
  var next=System.Text.Json.JsonSerializer.Deserialize<Session>(System.Text.Json.JsonSerializer.Serialize(state))!;
  if(scope=="all"){next=Store.Read<Session>(d.FileName);next.Validate();if(!Confirm("Replace current session with imported session?"))return;}
  else if(scope=="workspace"||scope=="groups"){var w=Store.Read<Workspace>(d.FileName);new Session{Workspaces=[w]}.Validate();if(scope=="workspace")next.Workspaces.Add(w);else{var dest=next.Workspaces[next.ActiveWorkspace];foreach(var g in w.Groups){var old=g.Id;g.Id=Guid.NewGuid().ToString();dest.Groups.Add(g);foreach(var t in w.Tabs.Where(t=>t.GroupId==old)){t.Id=Guid.NewGuid().ToString();t.GroupId=g.Id;dest.Tabs.Add(t);}}}}
  else {var list=Store.Read<List<Location>>(d.FileName);if(scope=="bookmarks")next.Bookmarks.AddRange(list);else next.Quick.AddRange(list);}
  next.Validate();state=next;filter=null;Save();Render();Status.Text="Imported "+scope;
 }catch(Exception ex){Fail(ex);}}
 void Help(object s,RoutedEventArgs e)=>MessageBox.Show(this,"Ctrl+T   New tab\nCtrl+W   Close tab\nCtrl+L   Address\nCtrl+K   Filter folder\nCtrl+Tab   Next tab\nCtrl+Shift+Tab   Previous tab\nAlt+Left/Right   Back/forward\nAlt+Up   Parent folder\nF5   Refresh\nF2   Rename\nCtrl+C/X/V   Copy/cut/paste\nCtrl+Shift+N   New folder\nDelete   Recycle\nEnter   Open selected\nF1   Shortcuts","Keyboard shortcuts");
 void Keys(object s,KeyEventArgs e){var m=Keyboard.Modifiers;var k=e.Key==Key.System?e.SystemKey:e.Key;bool ctrl=m.HasFlag(ModifierKeys.Control),alt=m.HasFlag(ModifierKeys.Alt),shift=m.HasFlag(ModifierKeys.Shift);
  if(k==Key.F1)Help(s,e);else if(ctrl&&k==Key.T)NewTab(s,e);else if(ctrl&&k==Key.W)CloseTab(s,e);else if(ctrl&&k==Key.L){Address.Focus();Address.SelectAll();}else if(ctrl&&k==Key.K)Search.Focus();else if(ctrl&&k==Key.Tab){var n=Tabs.Items.Count;if(n>0)Tabs.SelectedIndex=(Tabs.SelectedIndex+(shift?-1:1)+n)%n;}else if(alt&&k==Key.Left)Back(s,e);else if(alt&&k==Key.Right)Forward(s,e);else if(alt&&k==Key.Up)Up(s,e);else if(k==Key.F5)Refresh(s,e);else if(Keyboard.FocusedElement is TextBox)return;else if(k==Key.F2)RenameFile(s,e);else if(ctrl&&k==Key.C)Copy(s,e);else if(ctrl&&k==Key.X)Cut(s,e);else if(ctrl&&k==Key.V)Paste(s,e);else if(ctrl&&shift&&k==Key.N)NewFolder(s,e);else if(k==Key.Delete&&Files.IsKeyboardFocusWithin)Recycle(s,e);else if(k==Key.Enter&&Files.IsKeyboardFocusWithin&&Files.SelectedItem is Entry f)Open(f);else return;e.Handled=true;
 }
}
