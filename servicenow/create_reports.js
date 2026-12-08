// Run in Scripts - Background, scope Global.
// Creates four report definitions in sys_report.

function setIfValid(gr, field, value) {
    if (gr.isValidField(field)) {
        gr.setValue(field, value);
    }
}

var reports = [
    {
        title: 'Certificates by quantum status',
        table: 'u_quantum_certificate',
        type: 'bar',
        field: 'u_quantum_status',
        aggregate: 'COUNT',
        filter: ''
    },
    {
        title: 'Vulnerable expiring within 180 days',
        table: 'u_quantum_certificate',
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
        table: 'u_quantum_certificate',
        type: 'bar',
        field: 'u_algorithm',
        aggregate: 'COUNT',
        filter: ''
    }
];

for (var i = 0; i < reports.length; i++) {
    var def = reports[i];

    var gr = new GlideRecord('sys_report');
    gr.addQuery('title', def.title);
    gr.setLimit(1);
    gr.query();
    if (!gr.next()) {
        gr.newRecord();
    }

    setIfValid(gr, 'title', def.title);
    setIfValid(gr, 'table', def.table);
    setIfValid(gr, 'filter', def.filter);
    setIfValid(gr, 'type', def.type);
    setIfValid(gr, 'report_type', def.type === 'list' ? 'table' : 'chart');
    setIfValid(gr, 'chart_type', def.type);
    setIfValid(gr, 'field', def.field);
    setIfValid(gr, 'aggregate', def.aggregate || 'COUNT');
    setIfValid(gr, 'aggregate_type', def.aggregate || 'COUNT');
    setIfValid(gr, 'user', 'GLOBAL');
    setIfValid(gr, 'created_by_user', gs.getUserID());
    setIfValid(gr, 'is_published', true);

    gs.info('Created/updated report: ' + def.title + ' -> ' + gr.insert());
}
