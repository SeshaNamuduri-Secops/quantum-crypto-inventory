// Business Rule: Quantum vulnerable - create migration task
// Table: u_quantum_certificate | After insert | After update | Advanced

(function executeRule(current, previous) {
    if (current.u_priority != 'high') {
        return;
    }

    var existing = new GlideRecord('task');
    existing.addActiveQuery();
    existing.addQuery('short_description', 'CONTAINS', current.u_record_key);
    existing.query();
    if (existing.hasNext()) {
        return;
    }

    var task = new GlideRecord('task');
    task.initialize();
    task.short_description = 'Migrate ' + current.u_record_key + ' to PQC (' +
        current.u_algorithm + ', ' + current.u_days_to_expiry + ' days to expiry)';
    task.description = current.u_recommended_action +
        '\nSource: ' + current.u_source +
        '\nExposure: ' + current.u_exposure +
        '\nCriticality: ' + current.u_criticality;
    task.priority = parseInt(current.u_days_to_expiry, 10) <= 90 ? 1 : 2;

    var owner = current.u_owner || '';
    if (owner && owner !== 'unassigned') {
        var group = new GlideRecord('sys_user_group');
        group.addQuery('name', owner);
        group.setLimit(1);
        group.query();
        if (group.next()) {
            task.assignment_group = group.getUniqueValue();
        }
    }

    task.insert();
})(current, previous);
