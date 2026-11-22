<script lang="ts">
	import { onMount } from 'svelte';
	import { Editor } from '@tiptap/core';
	import StarterKit from '@tiptap/starter-kit';

	// links: Link-Schaltfläche anzeigen — nur aktivieren, wo das Backend Links auch speichert
	let { value = $bindable(''), readonly = false, links = false } = $props();

	let editorEl: HTMLDivElement;
	let editor: Editor | null = $state(null);

	onMount(() => {
		editor = new Editor({
			element: editorEl,
			extensions: [
				StarterKit.configure({
					link: links
						? { openOnClick: false, autolink: false, HTMLAttributes: { rel: 'noopener noreferrer' } }
						: false
				})
			],
			content: value || '',
			editable: !readonly,
			onUpdate({ editor: e }) {
				const html = e.getHTML();
				value = html === '<p></p>' ? '' : html;
			},
		});
		return () => editor?.destroy();
	});

	// Sync when parent sets a new value (e.g., after loadData)
	$effect(() => {
		if (editor && value !== editor.getHTML()) {
			editor.commands.setContent(value || '');
		}
	});

	function cmd(command: () => boolean) {
		editor?.chain().focus().run();
		command();
	}

	let linkOpen = $state(false);
	let linkUrl = $state('');
	let linkError = $state(false);

	function openLink() {
		linkUrl = (editor?.getAttributes('link').href as string | undefined) ?? '';
		linkError = false;
		linkOpen = true;
	}

	// Nur http(s) und mailto; ohne Schema wird https:// ergänzt. Alles andere (z. B. javascript:) wird abgelehnt.
	function normalizeUrl(raw: string): string | null {
		const u = raw.trim();
		if (!u) return null;
		if (/^(https?:\/\/|mailto:)/i.test(u)) return u;
		if (/^[a-z][a-z0-9+.-]*:/i.test(u)) return null;
		return `https://${u}`;
	}

	function applyLink() {
		if (!linkUrl.trim()) {
			removeLink();
			return;
		}
		const href = normalizeUrl(linkUrl);
		if (!href) {
			linkError = true;
			return;
		}
		editor?.chain().focus().extendMarkRange('link').setLink({ href }).run();
		linkOpen = false;
	}

	function removeLink() {
		editor?.chain().focus().extendMarkRange('link').unsetLink().run();
		linkOpen = false;
	}

	function isActive(name: string, attrs?: Record<string, unknown>): boolean {
		return editor?.isActive(name, attrs) ?? false;
	}
</script>

<div class="rich-text-editor border rounded {readonly ? 'readonly' : ''}">
	{#if !readonly && editor}
		<div class="toolbar border-bottom d-flex flex-wrap gap-1 p-2 bg-body-tertiary rounded-top">
			<button
				type="button"
				class="btn btn-sm {isActive('bold') ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleBold().run()}
				title="Fett"
			><b>B</b></button>

			<button
				type="button"
				class="btn btn-sm {isActive('italic') ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleItalic().run()}
				title="Kursiv"
			><i>I</i></button>

			<div class="vr mx-1"></div>

			<button
				type="button"
				class="btn btn-sm {isActive('heading', { level: 2 }) ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}
				title="Überschrift"
			>H2</button>

			<button
				type="button"
				class="btn btn-sm {isActive('heading', { level: 3 }) ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleHeading({ level: 3 }).run()}
				title="Unterüberschrift"
			>H3</button>

			<div class="vr mx-1"></div>

			<button
				type="button"
				class="btn btn-sm {isActive('bulletList') ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleBulletList().run()}
				title="Aufzählung"
			>•&nbsp;—</button>

			<button
				type="button"
				class="btn btn-sm {isActive('orderedList') ? 'btn-secondary' : 'btn-outline-secondary'}"
				onclick={() => editor?.chain().focus().toggleOrderedList().run()}
				title="Nummerierung"
			>1.&nbsp;—</button>

			{#if links}
				<div class="vr mx-1"></div>

				<button
					type="button"
					class="btn btn-sm {isActive('link') ? 'btn-secondary' : 'btn-outline-secondary'}"
					onclick={openLink}
					title="Link einfügen"
					aria-label="Link einfügen"
				><i class="bi bi-link-45deg"></i></button>
			{/if}

			<div class="vr mx-1"></div>

			<button
				type="button"
				class="btn btn-sm btn-outline-secondary"
				onclick={() => editor?.chain().focus().undo().run()}
				title="Rückgängig"
			>↩</button>

			<button
				type="button"
				class="btn btn-sm btn-outline-secondary"
				onclick={() => editor?.chain().focus().redo().run()}
				title="Wiederholen"
			>↪</button>
		</div>
	{/if}

	{#if links && linkOpen && !readonly}
		<div class="border-bottom d-flex flex-wrap gap-2 align-items-center p-2 bg-body-tertiary">
			<input
				type="text"
				class="form-control form-control-sm w-auto flex-grow-1 {linkError ? 'is-invalid' : ''}"
				placeholder="https://…"
				aria-label="Link-Adresse"
				bind:value={linkUrl}
				oninput={() => (linkError = false)}
				onkeydown={(e) => {
					if (e.key === 'Enter') {
						e.preventDefault();
						applyLink();
					}
				}}
			/>
			<button type="button" class="btn btn-sm btn-success" onclick={applyLink}>Übernehmen</button>
			{#if isActive('link')}
				<button type="button" class="btn btn-sm btn-danger" onclick={removeLink}>Link entfernen</button>
			{/if}
			<button type="button" class="btn btn-sm btn-secondary" onclick={() => (linkOpen = false)}>Abbrechen</button>
			{#if linkError}
				<div class="text-danger small w-100">Bitte eine Adresse mit http(s):// oder mailto: angeben.</div>
			{/if}
		</div>
	{/if}

	<div
		bind:this={editorEl}
		class="editor-content p-3"
	></div>
</div>

<style>
	.rich-text-editor {
		background: var(--bs-body-bg);
	}

	.rich-text-editor.readonly .editor-content {
		background: var(--bs-tertiary-bg);
	}

	.editor-content :global(.ProseMirror) {
		outline: none;
		min-height: 120px;
	}

	.editor-content :global(.ProseMirror p.is-editor-empty:first-child::before) {
		content: attr(data-placeholder);
		color: var(--bs-secondary-color);
		pointer-events: none;
		float: left;
		height: 0;
	}

	.editor-content :global(.ProseMirror h2) {
		font-size: 1.25rem;
		font-weight: 600;
		margin-top: 1rem;
		margin-bottom: 0.5rem;
	}

	.editor-content :global(.ProseMirror h3) {
		font-size: 1.1rem;
		font-weight: 600;
		margin-top: 0.75rem;
		margin-bottom: 0.25rem;
	}

	.editor-content :global(.ProseMirror a) {
		color: var(--bs-link-color);
		text-decoration: underline;
		cursor: text;
	}

	.editor-content :global(.ProseMirror ul),
	.editor-content :global(.ProseMirror ol) {
		padding-left: 1.5rem;
	}
</style>
