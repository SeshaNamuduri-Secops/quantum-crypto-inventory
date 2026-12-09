// Run in Scripts - Background, scope Global.
// Repairs the v2 import: deletes duplicate rows created today, sets Coalesce
// on u_record_key, and upserts all 22 rows from the v2 staging table.

var TARGET = 'u_quantum_certificate';
var SOURCE = 'u_quantum_cert_load_v2';

// 1. Delete the 22 duplicate rows created today.
var dup = new GlideRecord(TARGET);
dup.addQuery('sys_created_on', '>', '2026-12-09 00:00:00');
dup.query();
var deleted = 0;
while (dup.next()) {
    dup.deleteRecord();
    deleted++;
}
gs.info('Deleted duplicate rows: ' + deleted);

// 2. Set Coalesce on the record key mapping for future transforms.
var checkMap = new GlideRecord('sys_transform_entry');
if (checkMap.isValid()) {
    var entries = new GlideRecord('sys_transform_entry');
    entries.addQuery('source_field', 'u_record_key');
    entries.addQuery('target_field', 'u_record_key');
    entries.query();
    var fixed = 0;
    while (entries.next()) {
        entries.setValue('coalesce', true);
        entries.update();
        fixed++;
    }
    gs.info('Coalesce mappings fixed: ' + fixed);
} else {
    gs.info('sys_transform_entry not available; skipped coalesce fix');
}

// 3. Upsert from the staging table into the real table.
var fields = [
    'u_record_key', 'u_source', 'u_exposure', 'u_criticality', 'u_owner',
    'u_hostname', 'u_port', 'u_subject', 'u_issuer', 'u_algorithm',
    'u_key_size', 'u_signature_algorithm', 'u_valid_from', 'u_valid_to',
    'u_days_to_expiry', 'u_quantum_status', 'u_risk_score', 'u_priority',
    'u_recommended_action', 'u_last_scanned', 'u_scan_status', 'u_error'
];

var staging = new GlideRecord(SOURCE);
staging.query();
var inserted = 0;
var updated = 0;

while (staging.next()) {
    var key = staging.getValue('u_record_key');

    var target = new GlideRecord(TARGET);
    target.addQuery('u_record_key', key);
    target.setLimit(1);
    target.query();

    if (target.next()) {
        updated++;
    } else {
        target.newRecord();
        inserted++;
    }

    for (var i = 0; i < fields.length; i++) {
        var field = fields[i];
        if (staging.isValidField(field) && target.isValidField(field)) {
            target.setValue(field, staging.getValue(field));
        }
    }

    if (target.getValue('u_record_key') == key) {
        target.update();
    } else {
        target.insert();
    }
}

gs.info('Upsert complete: ' + inserted + ' inserted, ' + updated + ' updated');

var verify = new GlideRecord(TARGET);
verify.query();
gs.info('Final certificate rows: ' + verify.getRowCount());
