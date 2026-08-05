// ============================================================================
// CONFIGURATION
// ============================================================================

const BUCKET_NAME = 'pam-squad-config';
const SQUADS_FILE = 'squads.csv';
const MEMBERS_FILE = 'members.csv';
const PROJECT_ID = 'acme-devsecops';

// ============================================================================
// MAIN SYNC FUNCTION
// ============================================================================

function syncToGCS() {
 try {
 Logger.log('Starting sync to GCS...');
 
 var spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
 
 // Get sheets
 var squadsSheet = spreadsheet.getSheetByName('Squads');
 var membersSheet = spreadsheet.getSheetByName('Members');
 
 if (!squadsSheet || !membersSheet) {
 throw new Error('Required sheets not found. Need: Squads, Members');
 }
 
 // Convert to CSV
 var squadsCSV = sheetToCSV(squadsSheet);
 var membersCSV = sheetToCSV(membersSheet);
 
 Logger.log('Converted sheets to CSV');
 
 // Upload to GCS (using built-in OAuth)
 uploadToGCS(SQUADS_FILE, squadsCSV);
 uploadToGCS(MEMBERS_FILE, membersCSV);
 
 Logger.log('Sync completed successfully');
 
 // Update metadata with success
 updateMetadata(spreadsheet, ' Success');
 
 // NO EMAIL on success
 
 } catch (error) {
 Logger.log('Sync failed: ' + error.toString());
 
 // Update metadata with error
 try {
 updateMetadata(SpreadsheetApp.getActiveSpreadsheet(), ' Failed: ' + error.message);
 } catch (e) {}
 
 // ONLY send email on failure
 sendErrorEmail(error);
 
 throw error;
 }
}

// ============================================================================
// CSV CONVERSION
// ============================================================================

function sheetToCSV(sheet) {
 var data = sheet.getDataRange().getValues();
 var csv = '';
 
 for (var i = 0; i < data.length; i++) {
 var row = data[i];
 var rowData = [];
 
 for (var j = 0; j < row.length; j++) {
 var cell = row[j].toString();
 
 // Escape quotes and commas
 if (cell.indexOf(',') !== -1 || cell.indexOf('"') !== -1 || cell.indexOf('\n') !== -1) {
 cell = '"' + cell.replace(/"/g, '""') + '"';
 }
 
 rowData.push(cell);
 }
 
 csv += rowData.join(',') + '\n';
 }
 
 return csv;
}

// ============================================================================
// GCS UPLOAD (Using Apps Script Built-in OAuth)
// ============================================================================

function uploadToGCS(fileName, content) {
 try {
 // Get OAuth token (Apps Script built-in, auto-refreshed)
 var token = ScriptApp.getOAuthToken();
 
 // Upload to GCS
 var url = 'https://storage.googleapis.com/upload/storage/v1/b/' + BUCKET_NAME + '/o?uploadType=media&name=' + encodeURIComponent(fileName);
 
 var options = {
 method: 'post',
 contentType: 'text/csv',
 payload: content,
 headers: {
 'Authorization': 'Bearer ' + token
 },
 muteHttpExceptions: true
 };
 
 var response = UrlFetchApp.fetch(url, options);
 var responseCode = response.getResponseCode();
 
 if (responseCode !== 200 && responseCode !== 201) {
 throw new Error('GCS upload failed (' + responseCode + '): ' + response.getContentText());
 }
 
 Logger.log('Uploaded: ' + fileName + ' (' + content.length + ' bytes)');
 
 } catch (error) {
 Logger.log('Upload failed for ' + fileName + ': ' + error.toString());
 throw error;
 }
}

// ============================================================================
// METADATA UPDATE
// ============================================================================

function updateMetadata(spreadsheet, status) {
 try {
 var metadataSheet = spreadsheet.getSheetByName('Metadata');
 if (!metadataSheet) {
 // Create Metadata sheet if doesn't exist
 metadataSheet = spreadsheet.insertSheet('Metadata');
 metadataSheet.getRange('A1:B1').setValues([['Key', 'Value']]);
 metadataSheet.getRange('A2:A4').setValues([['Last Sync'], ['Status'], ['Version']]);
 metadataSheet.getRange('A1:B1').setFontWeight('bold');
 }
 
 metadataSheet.getRange('B2').setValue(new Date());
 metadataSheet.getRange('B3').setValue(status);
 metadataSheet.getRange('B4').setValue('1.0');
 
 } catch (e) {
 Logger.log('Warning: Could not update metadata: ' + e.toString());
 }
}

// ============================================================================
// ERROR NOTIFICATION (ONLY CALLED ON FAILURE)
// ============================================================================

function sendErrorEmail(error) {
 try {
 var recipient = 'devops-team@example.com';
 var subject = ' PAM Squad Sync Failed';
 var body = 'Error syncing PAM squad config to GCS:\n\n' + 
 ' Error: ' + error.toString() + '\n\n' +
 ' Time: ' + new Date().toString() + '\n' +
 ' Spreadsheet: ' + SpreadsheetApp.getActiveSpreadsheet().getUrl() + '\n\n' +
 ' Action Required:\n' +
 '1. Check the Apps Script execution logs\n' +
 '2. Verify GCS bucket permissions\n' +
 '3. Fix the issue and run testSync() manually\n\n' +
 'Apps Script Logs: https://script.google.com/home/executions';
 
 MailApp.sendEmail(recipient, subject, body);
 Logger.log('Error notification sent to ' + recipient);
 } catch (e) {
 Logger.log('Failed to send error email: ' + e.toString());
 }
}

// ============================================================================
// TRIGGERS SETUP
// ============================================================================

function setupTriggers() {
 // Delete existing triggers to avoid duplicates
 var triggers = ScriptApp.getProjectTriggers();
 for (var i = 0; i < triggers.length; i++) {
 ScriptApp.deleteTrigger(triggers[i]);
 }
 
 // Create new trigger: Every 5 minutes
 ScriptApp.newTrigger('syncToGCS')
 .timeBased()
 .everyMinutes(5)
 .create();
 
 Logger.log('Trigger created: syncToGCS will run every 5 minutes');
}

// ============================================================================
// MANUAL TEST FUNCTION
// ============================================================================

function testSync() {
 Logger.log('Running manual test...');
 syncToGCS();
 Logger.log('Manual test completed - check logs above for results');
}

// ============================================================================
// INITIAL SETUP (Run this once)
// ============================================================================

function initialSetup() {
 Logger.log('Running initial setup...');
 
 // Create Metadata sheet
 var spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
 var metadataSheet = spreadsheet.getSheetByName('Metadata');
 
 if (!metadataSheet) {
 metadataSheet = spreadsheet.insertSheet('Metadata');
 metadataSheet.getRange('A1:B1').setValues([['Key', 'Value']]);
 metadataSheet.getRange('A2:A4').setValues([['Last Sync'], ['Status'], ['Version']]);
 metadataSheet.getRange('A1:B1').setFontWeight('bold');
 metadataSheet.getRange('B4').setValue('1.0');
 Logger.log('Created Metadata sheet');
 }
 
 // Test sync
 Logger.log('Testing sync...');
 syncToGCS();
 
 // Setup trigger
 Logger.log('Setting up trigger...');
 setupTriggers();
 
 Logger.log('Initial setup completed!');
 Logger.log('Next: Check GCS bucket to verify files uploaded');
}
