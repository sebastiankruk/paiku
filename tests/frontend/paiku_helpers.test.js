/*
 * Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
 *
 * This file is part of the paiku project.
 *
 * paiku is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published
 * by the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * paiku is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with this program. If not, see <https://www.gnu.org/licenses/>.
 */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { describe, expect, it, vi } from 'vitest';

const SCRIPT_DIR = path.resolve(process.cwd(), 'app/static/script');

function loadScript(filename, sandboxExtras = {}) {
  const code = fs.readFileSync(path.join(SCRIPT_DIR, filename), 'utf8');
  const context = vm.createContext({
    console,
    document,
    window,
    Object,
    ...sandboxExtras,
  });
  vm.runInContext(code, context, { filename });
  return context;
}

describe('PaikuDatepicker', () => {
  it('honors explicit dpStart/dpEnd even when dpLabel is set', () => {
    let capturedOptions = null;
    let renderedLabel = '';

    const fakeMoment = (input) => {
      const val = input || '2026-12-26';
      const obj = {
        _val: val,
        clone: () => fakeMoment(val),
        subtract: () => fakeMoment('2026-11-26'),
        startOf: () => fakeMoment('2026-01-01'),
        format: (fmt) => (fmt === 'L' ? val : val),
      };
      return obj;
    };

    const fakeJQuery = (selector) => ({
      daterangepicker: (opts) => {
        capturedOptions = opts;
      },
      html: (txt) => {
        if (selector.endsWith(' span')) renderedLabel = txt;
      },
    });

    const ctx = loadScript('paiku-datepicker.js', {
      moment: fakeMoment,
      $: fakeJQuery,
    });
    vm.runInContext(
      "PaikuDatepicker('dp', 'this_year', '2026-01-01', '2026-12-26', '2026-12-27');",
      ctx,
    );

    expect(capturedOptions.startDate._val).toBe('2026-01-01');
    expect(capturedOptions.endDate._val).toBe('2026-12-26');
    expect(renderedLabel).toBe('Ten rok');
  });

  it('uses custom range label when dpLabel is empty', () => {
    let renderedLabel = '';
    const fakeMoment = (input) => ({
      _val: input || '2026-12-26',
      clone: () => fakeMoment(input),
      subtract: () => fakeMoment('2026-11-26'),
      startOf: () => fakeMoment('2026-01-01'),
      format: () => input || '2026-12-26',
    });
    const fakeJQuery = () => ({
      daterangepicker: () => {},
      html: (txt) => {
        renderedLabel = txt;
      },
    });
    const ctx = loadScript('paiku-datepicker.js', {
      moment: fakeMoment,
      $: fakeJQuery,
    });
    vm.runInContext(
      "PaikuDatepicker('dp', '', '2026-02-01', '2026-02-14', '2026-12-27');",
      ctx,
    );
    expect(renderedLabel).toBe('2026-02-01 - 2026-02-14');
  });
});

describe('bills.js', () => {
  it('reveals estimate refresh button on input change', () => {
    let changeHandler = null;
    const removeClass = vi.fn();
    const fakeJQuery = (selector) => ({
      change: (fn) => {
        if (selector === '.pb_refresh_onchange') changeHandler = fn;
      },
      removeClass,
    });
    loadScript('bills.js', { $: fakeJQuery });
    expect(typeof changeHandler).toBe('function');
    changeHandler({});
    expect(removeClass).toHaveBeenCalledWith('visually-hidden');
  });
});

describe('login.js', () => {
  it('does not override demo button that already carries formaction', () => {
    document.body.innerHTML = `
      <form class="paiku-login">
        <input id="inputLogin" value="" />
        <button class="btn-demo" formaction="/profile/demo-login" type="submit">Demo</button>
      </form>
    `;
    const listeners = {};
    const origAdd = document.addEventListener.bind(document);
    document.addEventListener = (type, fn) => {
      listeners[type] = fn;
      return origAdd(type, fn);
    };
    loadScript('login.js');
    listeners.DOMContentLoaded();
    const btn = document.querySelector('button.btn-demo');
    expect(btn.getAttribute('formaction')).toBe('/profile/demo-login');
  });
});
