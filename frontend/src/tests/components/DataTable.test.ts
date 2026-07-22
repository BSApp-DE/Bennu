import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, beforeEach } from 'vitest';
import DataTable from '$lib/components/DataTable.svelte';
import type { Column } from '$lib/components/DataTable.svelte';

type Row = { id: number; name: string; city: string };

const columns: Column[] = [
	{ key: 'name', label: 'Name' },
	{ key: 'city', label: 'Stadt' }
];

const data: Row[] = [
	{ id: 1, name: 'Alpha', city: 'Berlin' },
	{ id: 2, name: 'Beta', city: 'München' },
	{ id: 3, name: 'Gamma', city: 'Hamburg' }
];

describe('DataTable', () => {
	it('renders all column headers', () => {
		render(DataTable<Row>, { data, columns });
		expect(screen.getByText('Name')).toBeInTheDocument();
		expect(screen.getByText('Stadt')).toBeInTheDocument();
	});

	it('renders all data rows', () => {
		render(DataTable<Row>, { data, columns });
		expect(screen.getByText('Alpha')).toBeInTheDocument();
		expect(screen.getByText('Beta')).toBeInTheDocument();
		expect(screen.getByText('Gamma')).toBeInTheDocument();
	});

	it('shows empty state when data is empty', () => {
		render(DataTable<Row>, { data: [], columns });
		// "Keine Einträge vorhanden." is shown when no data and no filter
		expect(screen.getByRole('row', { name: /keine/i })).toBeInTheDocument();
	});

	it('filters rows by search input', async () => {
		const user = userEvent.setup();
		render(DataTable<Row>, { data, columns });
		const search = screen.getByRole('searchbox');
		await user.type(search, 'Alpha');
		expect(screen.getByText('Alpha')).toBeInTheDocument();
		expect(screen.queryByText('Beta')).not.toBeInTheDocument();
	});

	it('shows no-results row when filter matches nothing', async () => {
		const user = userEvent.setup();
		render(DataTable<Row>, { data, columns });
		const search = screen.getByRole('searchbox');
		await user.type(search, 'XYZ_NICHT_VORHANDEN');
		// When filter is active and no results, a different empty message is shown
		const rows = screen.getAllByRole('row');
		// 1 header row + 1 empty-state row
		expect(rows).toHaveLength(2);
	});

	it('sorts ascending on header click', async () => {
		const user = userEvent.setup();
		render(DataTable<Row>, { data, columns });
		await user.click(screen.getByText('Name'));
		const cells = screen.getAllByRole('cell');
		expect(cells[0]).toHaveTextContent('Alpha');
	});

	it('sorts descending on second header click', async () => {
		const user = userEvent.setup();
		render(DataTable<Row>, { data, columns });
		const nameHeader = screen.getByText('Name');
		await user.click(nameHeader);
		await user.click(nameHeader);
		const cells = screen.getAllByRole('cell');
		expect(cells[0]).toHaveTextContent('Gamma');
	});

	it('renders filter input when filterable=true', () => {
		render(DataTable<Row>, { data, columns, filterable: true });
		expect(screen.getByRole('searchbox')).toBeInTheDocument();
	});

	it('hides filter input when filterable=false', () => {
		render(DataTable<Row>, { data, columns, filterable: false, paginated: false });
		expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
	});

	it('shows pagination nav when more rows than page size', () => {
		const manyRows = Array.from({ length: 15 }, (_, i) => ({
			id: i,
			name: `Row ${i}`,
			city: 'X'
		}));
		render(DataTable<Row>, { data: manyRows, columns, pageSize: 10 });
		expect(screen.getByRole('navigation')).toBeInTheDocument();
	});

	it('hides pagination when paginated=false', () => {
		render(DataTable<Row>, { data, columns, paginated: false });
		expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
	});

	it('navigates to next page', async () => {
		const user = userEvent.setup();
		const manyRows = Array.from({ length: 15 }, (_, i) => ({
			id: i,
			name: `Eintrag ${String(i).padStart(2, '0')}`,
			city: 'X'
		}));
		render(DataTable<Row>, { data: manyRows, columns, pageSize: 10 });
		expect(screen.getByText('Eintrag 00')).toBeInTheDocument();
		expect(screen.queryByText('Eintrag 10')).not.toBeInTheDocument();
		const nextBtn = screen.getByRole('button', { name: '›' });
		await user.click(nextBtn);
		expect(screen.getByText('Eintrag 10')).toBeInTheDocument();
		expect(screen.queryByText('Eintrag 00')).not.toBeInTheDocument();
	});

	describe('persistKey (Issue #146)', () => {
		const manyRows = Array.from({ length: 15 }, (_, i) => ({
			id: i,
			name: `Eintrag ${String(i).padStart(2, '0')}`,
			city: 'X'
		}));

		beforeEach(() => {
			sessionStorage.clear();
		});

		it('remembers the current page across remounts when persistKey is set', async () => {
			const user = userEvent.setup();
			const { unmount } = render(DataTable<Row>, {
				data: manyRows,
				columns,
				pageSize: 10,
				persistKey: 'test-table'
			});
			await user.click(screen.getByRole('button', { name: '›' }));
			expect(screen.getByText('Eintrag 10')).toBeInTheDocument();
			unmount();

			render(DataTable<Row>, {
				data: manyRows,
				columns,
				pageSize: 10,
				persistKey: 'test-table'
			});
			expect(screen.getByText('Eintrag 10')).toBeInTheDocument();
			expect(screen.queryByText('Eintrag 00')).not.toBeInTheDocument();
		});

		it('does not persist or restore page when persistKey is not set', async () => {
			const user = userEvent.setup();
			const { unmount } = render(DataTable<Row>, { data: manyRows, columns, pageSize: 10 });
			await user.click(screen.getByRole('button', { name: '›' }));
			expect(screen.getByText('Eintrag 10')).toBeInTheDocument();
			unmount();

			render(DataTable<Row>, { data: manyRows, columns, pageSize: 10 });
			expect(screen.getByText('Eintrag 00')).toBeInTheDocument();
		});
	});
});
