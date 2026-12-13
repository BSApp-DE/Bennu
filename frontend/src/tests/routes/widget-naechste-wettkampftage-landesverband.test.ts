import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WidgetNaechsteWettkampftage from '../../lib/components/homepage/WidgetNaechsteWettkampftage.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/homepage', () => ({ homepageApi: { getNaechsteTermine: vi.fn() } }));

import { homepageApi } from '$lib/api/homepage';

const getTermine = homepageApi.getNaechsteTermine as ReturnType<typeof vi.fn>;

function termin(id: number, association: string | null) {
	return {
		id,
		date: '2027-01-16',
		day_number: 1,
		location_name: 'Ort',
		location_info: '',
		start_time: '10:00',
		host_name: null,
		event_name: 'Landesliga 2026',
		league_name: 'Landesliga',
		league_id: id,
		event_id: id,
		association_name: association
	};
}

describe('Widget Nächste Wettkampftage — Landesverband als Badge', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	async function ready() {
		render(WidgetNaechsteWettkampftage, { count: 3 });
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
	}

	it('zeigt bei gleichnamigen Ligen den jeweiligen Landesverband', async () => {
		getTermine.mockResolvedValue([
			{
				date: '2027-01-16',
				count: 2,
				leagues: [
					{ id: 1, name: 'Landesliga' },
					{ id: 2, name: 'Landesliga' }
				],
				appointments: [termin(1, 'Baden'), termin(2, 'Württemberg')]
			}
		]);
		await ready();
		expect(screen.getAllByText('Landesliga')).toHaveLength(2);
		expect(screen.getByText('Baden')).toHaveClass('badge');
		expect(screen.getByText('Württemberg')).toHaveClass('badge');
	});

	it('zeigt kein Badge, wenn kein Landesverband bekannt ist', async () => {
		getTermine.mockResolvedValue([
			{
				date: '2027-01-16',
				count: 1,
				leagues: [{ id: 1, name: 'Landesliga' }],
				appointments: [termin(1, null)]
			}
		]);
		await ready();
		expect(screen.getByText('Landesliga')).toBeInTheDocument();
		expect(document.querySelector('.badge')).toBeNull();
	});
});
