ObjC.import('CoreGraphics');
var list = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo($.kCGWindowListOptionOnScreenOnly, 0)));
list.filter(function(w){return w.kCGWindowOwnerName==='Zoom'}).map(function(w){return '['+(w.kCGWindowName||'?')+'] '+Math.round(w.kCGWindowBounds.Width)+'x'+Math.round(w.kCGWindowBounds.Height)}).join(' ; ');
