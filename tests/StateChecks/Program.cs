using Folio;
var root=Path.Combine(Path.GetTempPath(),"folio-test-"+Guid.NewGuid());
Directory.CreateDirectory(root);
try{
 var s=Session.Default();s.Validate();
 var p=Path.Combine(root,"session.json");
 var g=new Group{Name="Engineering"};var w=s.Workspaces[0];w.Groups.Add(g);w.Tabs[0].GroupId=g.Id;
 Store.Save(p,s);w.Name="Updated";Store.Save(p,s);
 var restored=Store.Read<Session>(p);restored.Validate();
 if(restored.Workspaces[0].Name!="Updated"||restored.Workspaces[0].Tabs[0].GroupId!=g.Id)throw new Exception("Round-trip failed");
 if(Store.Read<Session>(p+".bak").Workspaces[0].Name!="Personal")throw new Exception("Backup failed");
 restored.Workspaces[0].Tabs[0].GroupId="missing";restored.Validate();
 if(restored.Workspaces[0].Tabs[0].GroupId!=null)throw new Exception("Orphan repair failed");
 try{new Session().Validate();throw new Exception("Invalid session accepted");}catch(InvalidDataException){}
 Console.WriteLine("State checks passed");
}finally{Directory.Delete(root,true);}
