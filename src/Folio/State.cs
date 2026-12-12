using System.IO;
using System.Text.Json;
namespace Folio;
public class Location { public string Name {get;set;}=""; public string Path {get;set;}=""; }
public class Group { public string Id {get;set;}=Guid.NewGuid().ToString(); public string Name {get;set;}=""; }
public class FileTab {
 public string Id {get;set;}=Guid.NewGuid().ToString(); public string Path {get;set;}=""; public string? GroupId {get;set;}
 public List<string> Back {get;set;}=[]; public List<string> Forward {get;set;}=[];
 public string Label => System.IO.Path.GetFileName(Path.TrimEnd('\\','/')) is {Length:>0} n ? n : Path;
}
public class Workspace {public string Name {get;set;}=""; public List<FileTab> Tabs {get;set;}=[]; public List<Group> Groups {get;set;}=[]; public string? ActiveTab {get;set;}}
public class Session {
 public int Version {get;set;}=1; public int ActiveWorkspace {get;set;}=0; public List<Workspace> Workspaces {get;set;}=[]; public List<Location> Bookmarks {get;set;}=[]; public List<Location> Quick {get;set;}=[];
 public static string Home => Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
 public static Session Default()=>new(){Workspaces=[new(){Name="Personal",Tabs=[new(){Path=Home}]}],Quick=[new(){Name="Home",Path=Home},new(){Name="Desktop",Path=Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory)}]};
 public void Validate(){
  if(Version!=1 || Workspaces is null || Bookmarks is null || Quick is null || Workspaces.Count==0) throw new InvalidDataException("Invalid session.");
  if(Workspaces.Count>200 || Bookmarks.Count>10000 || Quick.Count>10000) throw new InvalidDataException("Import too large.");
  foreach(var w in Workspaces){
   if(w is null || string.IsNullOrWhiteSpace(w.Name)||w.Tabs is null||w.Groups is null||w.Tabs.Count>2000) throw new InvalidDataException("Invalid workspace.");
   if(w.Tabs.Count==0) w.Tabs.Add(new(){Path=Home});
   if(w.Tabs.Any(t=>t is null||string.IsNullOrWhiteSpace(t.Path)||string.IsNullOrWhiteSpace(t.Id)||t.Back is null||t.Forward is null)||w.Tabs.Select(t=>t.Id).Distinct().Count()!=w.Tabs.Count) throw new InvalidDataException("Invalid tabs.");
   if(w.Groups.Any(g=>g is null||string.IsNullOrWhiteSpace(g.Id)||string.IsNullOrWhiteSpace(g.Name))||w.Groups.Select(g=>g.Id).Distinct().Count()!=w.Groups.Count) throw new InvalidDataException("Invalid groups.");
   foreach(var t in w.Tabs) if(!w.Groups.Any(g=>g.Id==t.GroupId)) t.GroupId=null;
   if(!w.Tabs.Any(t=>t.Id==w.ActiveTab)) w.ActiveTab=w.Tabs[0].Id;
  }
  if(Bookmarks.Concat(Quick).Any(l=>l is null||string.IsNullOrWhiteSpace(l.Name)||string.IsNullOrWhiteSpace(l.Path))) throw new InvalidDataException("Invalid location.");
  ActiveWorkspace=Math.Clamp(ActiveWorkspace,0,Workspaces.Count-1);
 }
}
public static class Store {
 public static readonly JsonSerializerOptions Options=new(){WriteIndented=true};
 public static readonly string PathName=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Folio","session.json");
 public static T Read<T>(string path) where T:class{if(new FileInfo(path).Length>16*1024*1024)throw new InvalidDataException("File exceeds 16 MB."); return JsonSerializer.Deserialize<T>(File.ReadAllText(path),Options)??throw new InvalidDataException("Invalid JSON.");}
 public static Session Load(out string notice){
  foreach(var p in new[]{PathName,PathName+".bak"})try{if(!File.Exists(p))continue;var s=Read<Session>(p);s.Validate();notice=p==PathName?"Session restored":"Recovered previous session";return s;}catch(Exception){}
  notice=File.Exists(PathName)||File.Exists(PathName+".bak")?"Session could not be recovered; new session":"Ready";return Session.Default();
 }
 public static void Save<T>(string path,T value){
  Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
  var tmp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
  try{using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){JsonSerializer.Serialize(f,value,Options);f.Flush(true);}
   if(File.Exists(path))File.Replace(tmp,path,path+".bak",true);else File.Move(tmp,path);
  }finally{if(File.Exists(tmp))File.Delete(tmp);}
 }
}
