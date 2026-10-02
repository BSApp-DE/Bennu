import { render } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import ConfirmModal from '$lib/components/ConfirmModal.svelte';

describe('ConfirmModal confirmIcon (Issue #81)', () => {
	it('nutzt standardmäßig das trash-Icon', () => {
		render(ConfirmModal, {
			open: true,
			confirmLabel: 'Löschen',
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		expect(document.body.querySelector('.bi-trash')).not.toBeNull();
	});

	it('übernimmt ein abweichendes confirmIcon', () => {
		render(ConfirmModal, {
			open: true,
			confirmIcon: 'person-dash',
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		expect(document.body.querySelector('.bi-person-dash')).not.toBeNull();
		expect(document.body.querySelector('.bi-trash')).toBeNull();
	});
});
