// Run in Scripts - Background, scope Global.
// Adds context columns, adds the demo_synthetic choice, removes duplicate
// Business Rules, installs the final Business Rule script, and creates the
// four reports. The CSV import set/transform still has to be done in the UI.

function setIfValid(gr, field, value) {
    if (gr.isValidField(field)) {
        gr.setValue(field, value);
    }
}

function ensureColumn(table, element, label, maxLength) {
    var gr = new GlideRecord('sys_dictionary');
    gr.addQuery('name', table);
    gr.addQuery('element', element);
    gr.setLimit(1);
    gr.query();
    var isNew = !gr.next();
    if (isNew) {
        gr.newRecord();
    }
    gr.setValue('name', table);
    gr.setValue('element', element);
    gr.setValue('column_label', label);
    gr.setValue('column_type', 'string');
    gr.setValue('max_length', maxLength);
    gr.setValue('active', true);
    var id = isNew ? gr.insert() : gr.update();
    gs.info('Column ' + element + ' -> ' + id);
}

function ensureChoice(table, element, value, label) {
    var gr = new GlideRecord('sys_choice');
    gr.addQuery('name', table);
    gr.addQuery('element', element);
    gr.addQuery('value', value);
    gr.setLimit(1);
    gr.query();
    if (gr.next()) {
        return;
    }
    gr.newRecord();
    gr.setValue('name', table);
    gr.setValue('element', element);
    gr.setValue('value', value);
    gr.setValue('label', label);
    gr.setValue('inactive', false);
    gr.insert();
    gs.info('Added choice ' + value + ' to ' + element);
}

var TABLE = 'u_quantum_certificate';

// 1. Context columns.
ensureColumn(TABLE, 'u_source', 'Source', 40);
ensureColumn(TABLE, 'u_exposure', 'Exposure', 40);
ensureColumn(TABLE, 'u_criticality', 'Criticality', 40);
ensureColumn(TABLE, 'u_owner', 'Owner', 80);

// 2. Scan status choice used by the synthetic demo records.
ensureChoice(TABLE, 'u_scan_status', 'demo_synthetic', 'Demo synthetic');

// 3. Final Business Rule script.
var brScript = [
    "// Create one migration task per high-priority certificate.",
    "(function executeRule(current, previous) {",
    "    if (current.u_priority != 'high') {",
    "        return;",
    "    }",
    "",
    "    var existing = new GlideRecord('task');",
    "    existing.addActiveQuery();",
    "    existing.addQuery('short_description', 'CONTAINS', current.u_record_key);",
    "    existing.query();",
    "    if (existing.hasNext()) {",
    "        return;",
    "    }",
    "",
    "    var task = new GlideRecord('task');",
    "    task.initialize();",
    "    task.short_description = 'Migrate ' + current.u_record_key + ' to PQC (' +",
    "        current.u_algorithm + ', ' + current.u_days_to_expiry + ' days to expiry)';",
    "    task.description = current.u_recommended_action +",
    "        '\\nSource: ' + current.u_source +",
    "        '\\nExposure: ' + current.u_exposure +",
    "        '\\nCriticality: ' + current.u_criticality;",
    "    task.priority = parseInt(current.u_days_to_expiry, 10) <= 90 ? 1 : 2;",
    "",
    "    var owner = current.u_owner || '';",
    "    if (owner && owner !== 'unassigned') {",
    "        var group = new GlideRecord('sys_user_group');",
    "        group.addQuery('name', owner);",
    "        group.setLimit(1);",
    "        group.query();",
    "        if (group.next()) {",
    "            task.assignment_group = group.getUniqueValue();",
    "        }",
    "    }",
    "",
    "    task.insert();",
    "})(current, previous);"
].join('\n');

// Keep one rule, delete the rest, then install the final script.
var rules = new GlideRecord('sys_script');
rules.addQuery('collection', TABLE);
rules.addQuery('name', 'CONTAINS', 'Quantum vulnerable - create migration');
rules.query();
var keepId = null;
var deleted = 0;
while (rules.next()) {
    if (keepId === null) {
        keepId = rules.getUniqueValue();
    } else {
        rules.deleteRecord();
        deleted++;
    }
}

if (keepId === null) {
    var newRule = new GlideRecord('sys_script');
    newRule.newRecord();
    newRule.setValue('name', 'Quantum vulnerable - create migration task');
    newRule.setValue('collection', TABLE);
    newRule.setValue('when', 'after');
    newRule.setValue('insert', true);
    newRule.setValue('update', true);
    newRule.setValue('advanced', true);
    newRule.setValue('active', true);
    newRule.setValue('script', brScript);
    keepId = newRule.insert();
} else {
    var br = new GlideRecord('sys_script');
    if (br.get(keepId)) {
        br.setValue('name', 'Quantum vulnerable - create migration task');
        br.setValue('collection', TABLE);
        br.setValue('when', 'after');
        br.setValue('insert', true);
        br.setValue('update', true);
        br.setValue('advanced', true);
        br.setValue('active', true);
        br.setValue('script', brScript);
        br.update();
    }
}
gs.info('Business rule kept: ' + keepId + ', duplicates deleted: ' + deleted);

// 4. Reports.
var reports = [
    {
        title: 'Certificates by quantum status',
        table: TABLE,
        type: 'bar',
        field: 'u_quantum_status',
        aggregate: 'COUNT',
        filter: ''
    },
    {
        title: 'Vulnerable expiring within 180 days',
        table: TABLE,
        type: 'list',
        field: '',
        aggregate: '',
        filter: 'u_quantum_status=quantum-vulnerable^u_days_to_expiry<=180'
    },
    {
        title: 'Open migration tasks by priority',
        table: 'task',
        type: 'bar',
        field: 'priority',
        aggregate: 'COUNT',
        filter: 'active=true^short_descriptionLIKEMigrate'
    },
    {
        title: 'Certificates by algorithm',
        table: TABLE,
        type: 'bar',
        field: 'u_algorithm',
        aggregate: 'COUNT',
        filter: ''
    }
];

for (var i = 0; i < reports.length; i++) {
    var def = reports[i];
    var report = new GlideRecord('sys_report');
    report.addQuery('title', def.title);
    report.setLimit(1);
    report.query();
    var reportIsNew = !report.next();
    if (reportIsNew) {
        report.newRecord();
    }
    setIfValid(report, 'title', def.title);
    setIfValid(report, 'table', def.table);
    setIfValid(report, 'filter', def.filter);
    setIfValid(report, 'type', def.type);
    setIfValid(report, 'report_type', def.type === 'list' ? 'table' : 'chart');
    setIfValid(report, 'chart_type', def.type);
    setIfValid(report, 'field', def.field);
    setIfValid(report, 'aggregate', def.aggregate || 'COUNT');
    setIfValid(report, 'aggregate_type', def.aggregate || 'COUNT');
    setIfValid(report, 'user', 'GLOBAL');
    setIfValid(report, 'created_by_user', gs.getUserID());
    setIfValid(report, 'is_published', true);
    var reportId = reportIsNew ? report.insert() : report.update();
    gs.info('Report ' + def.title + ' -> ' + reportId);
}

// 5. Verification counts.
var dict = new GlideRecord('sys_dictionary');
dict.addQuery('name', TABLE);
dict.query();
gs.info('Dictionary rows for ' + TABLE + ': ' + dict.getRowCount());

var finalRules = new GlideRecord('sys_script');
finalRules.addQuery('collection', TABLE);
finalRules.addQuery('name', 'CONTAINS', 'Quantum vulnerable - create migration');
finalRules.query();
gs.info('Active migration rules remaining: ' + finalRules.getRowCount());
