import ExcelJS from 'exceljs'
export async function exportExcel(name, headers, rows, extraSheets = [], context = null) {
  try {
    const book = new ExcelJS.Workbook()
    for (const sheet of [{name:'Données',headers,rows,percentColumns:context?.percentColumns}, ...extraSheets]) {
      const headerRow = context ? 5 : 1
      const ws = book.addWorksheet(sheet.name, {views:[{state:'frozen',ySplit:headerRow}]})
      if(context){
        ws.addRow(['UM6P — Rapport statistique']);ws.addRow(['Périmètre',context.scope]);ws.addRow(['Date et heure (Maroc)',context.timestamp]);ws.addRow([]);
        ws.getRow(1).font={bold:true,size:14};
      }
      ws.addRow(sheet.headers)
      for (const row of sheet.rows) ws.addRow(row.map(v => v == null ? '' : typeof v === 'number' && Number.isFinite(v) ? v : String(v)))
      ws.getRow(headerRow).font = {bold:true,color:{argb:'FFFFFFFF'}}
      ws.getRow(headerRow).fill = {type:'pattern',pattern:'solid',fgColor:{argb:'FF194D3D'}}
      ws.getRow(headerRow).height = 24
      ws.columns.forEach((col,i) => {col.width=Math.min(55,Math.max(14,String(sheet.headers[i]).length+4,...sheet.rows.slice(0,200).map(r=>String(r[i]??'').length+2)));col.alignment={vertical:'middle',wrapText:true}})
      if(context){ws.getColumn(1).width=Math.max(ws.getColumn(1).width,32);if(sheet.headers.length>1)ws.getColumn(2).width=Math.max(ws.getColumn(2).width,35)}
      if(sheet.percentColumns)for(const i of sheet.percentColumns)for(let r=headerRow+1;r<=ws.rowCount;r++){const cell=ws.getCell(r,i);if(typeof cell.value==='number'){cell.value/=100;cell.numFmt='0.00%'}}
      ws.autoFilter = {from:{row:headerRow,column:1},to:{row:Math.max(headerRow,ws.rowCount),column:sheet.headers.length}}
    }
    const buffer=await book.xlsx.writeBuffer()
    const url=URL.createObjectURL(new Blob([buffer],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}))
    const a=document.createElement('a');a.href=url;a.download=name+'.xlsx';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)
  } catch(e) { console.error(e);window.alert('Impossible de générer le fichier Excel.') }
}
