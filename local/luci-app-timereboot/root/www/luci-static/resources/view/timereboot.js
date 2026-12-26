'use strict';
'require view';
'require form';

return view.extend({
    render: function() {
        const map = new form.Map('timereboot', '定时重启');
        const section = map.section(form.NamedSection, 'daily', 'schedule');
        section.option(form.Flag, 'enabled', '每天自动重启').rmempty = false;
        for (const [key, label, count] of [['hour', '小时', 24], ['minute', '分钟', 60]]) {
            const option = section.option(form.ListValue, key, label);
            for (let i = 0; i < count; i++)
                option.value(String(i), String(i).padStart(2, '0'));
            option.rmempty = false;
        }
        return map.render();
    }
});
