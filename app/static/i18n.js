/* VibeRef — interface strings.
   To add a language: copy the "en" block, translate it, and add it to I18N under its code (e.g. "es").
   Missing keys fall back to English. A value can be { one, other } for plurals.
   Variables: {n}, {name}… */
'use strict';

const I18N = {
  en: {
    _name: 'English',
    // general
    loading: 'Loading…', cancel: 'Cancel', save: 'Save', add: 'Add', apply: 'Apply', copy: 'Copy', copied: 'Copied',
    copy_failed: 'Copy not possible (insecure context)', delete: 'Delete', edit: 'Edit', none_dash: '—',
    untitled: '(untitled)', session_expired: 'Session expired', upload_failed: 'Upload failed',
    size_b: '{n} B', size_kb: '{n} KB', size_mb: '{n} MB',
    // nav
    nav_refs: 'References', nav_add: 'Add', nav_admin: 'Administration', logout: 'Log out', my_account: 'My account',
    // theme & language
    theme_auto: 'Auto', theme_light: 'Light', theme_dark: 'Dark',
    theme_label: 'Theme', theme_system: ' (follows the system)', lang_label: 'Language', lang_auto: 'Auto',
    // login
    tagline: 'Shared bibliography', new_account: 'New account', username: 'Username', password: 'Password',
    full_name_opt: 'Full name (optional)', email_opt: 'E-mail (optional)', sign_in: 'Sign in', create_my_account: 'Create my account',
    register_hint: 'At least {n} characters. You will only see your own references until an administrator gives you access to tags.',
    create_account: 'Create an account', have_account: 'I already have an account',
    // list
    search_ph: 'Search (title, author, year, key, DOI, tag…)', add_btn: '+ Add', reload: 'Reload', tags: 'Tags',
    no_tags_yet: 'no tags yet', untagged_n: 'untagged ({n})', match_any: 'at least one', match_all: 'all', clear: 'clear',
    refs_count: { one: '{shown} / {n} reference', other: '{shown} / {n} references' },
    with_pdf: 'with PDF', unread_only: 'unread only', columns: 'Columns', per_page: 'Per page',
    tag_display: 'Tag displayed ({n})', export_bib_n: 'Export .bib ({n})', export_all_title: 'Export every reference shown (filters applied)',
    checked_n: { one: '{n} checked', other: '{n} checked' }, tag_untag: 'Tag / untag', export_bib: 'Export .bib',
    mark_read: 'Mark read', mark_unread: 'Mark unread', delete_ellipsis: 'Delete…', delete_n_ellipsis: 'Delete ({n})…',
    delete_only_own: 'You can only delete the references you added', uncheck_all: 'uncheck all',
    col_pdf: 'PDF', col_link: 'Link', col_read: 'Read', col_year: 'Year', col_authors: 'Authors', col_title: 'Title', col_tags: 'Tags',
    col_key: 'Key', col_owner: 'Added by', col_added: 'Added',
    check_displayed: 'Check / uncheck every reference displayed (all pages)', open_pdf: 'Open the PDF', filter_on_tag: 'Filter on this tag',
    read_toggle: 'Read / unread (personal)', no_match: 'No reference matches the filters.',
    empty_title: 'No visible reference.', empty_hint: 'Add some (.bib import, pasted BibTeX or DOI), or ask an administrator for access to tags.',
    add_refs: 'Add references', prev: '‹ Previous', next: 'Next ›', page_n: 'Page {p} / {n}',
    // bulk dialogs
    tags_of_n: { one: 'Tags of {n} reference', other: 'Tags of {n} references' },
    add_label: 'Add', remove_label: 'Remove',
    tag_add_menu: 'Add a tag', tag_remove_menu: 'Remove a tag', tag_filter: 'Filter…', tag_filter_or_new: 'Filter or type a new tag…',
    tag_create: 'create', tag_none: 'No tag', tag_none_type: 'Type the name of a new tag', tag_none_chosen: 'no tag chosen',
    bulk_tags_hint: 'Only references you can edit are changed. Adding a tag shares the reference with the accounts that have access to that tag.',
    n_changed: { one: '{n} reference changed', other: '{n} references changed' }, n_refused: ', {n} refused (insufficient rights)',
    delete_n_q: { one: 'Delete {n} reference?', other: 'Delete {n} references?' },
    delete_final: 'This cannot be undone.', delete_final_pdf: { one: 'This cannot be undone, and also erases {n} PDF.', other: 'This cannot be undone, and also erases {n} PDFs.' },
    and_n_more: '… and {n} more', delete_refused_hint: '{n} checked reference(s) will not be deleted: only their author and administrators can do it.',
    delete_forever: 'Delete permanently', n_deleted: { one: '{n} reference deleted', other: '{n} references deleted' },
    n_marked_read: { one: '{n} marked read', other: '{n} marked read' }, n_marked_unread: { one: '{n} marked unread', other: '{n} marked unread' },
    // reference page
    back_refs: '← References', ref_not_found: 'Reference not found or not accessible.', back_list: '← Back to the list',
    no_tag_own: 'No tag: only you (if you added it) and administrators see this reference.',
    no_tag: 'No tag', tag_share_hint: 'Adding a tag shares this reference with the accounts that have access to that tag.',
    pdf: 'PDF', no_pdf: 'No PDF for this reference.', open: 'Open', preview_here: 'Preview here', hide_preview: 'Hide preview',
    download: 'Download', pdf_saved: 'PDF saved', pdf_deleted: 'PDF deleted', delete_pdf_q: 'Delete the PDF of this reference?',
    replace_pdf_q: 'Replace the current PDF with “{name}”?', pdf_too_big: 'PDF too big ({n} MB max)',
    drop_replace: 'Drop a PDF here to replace it, or click', drop_new: 'Drop a PDF here, or click to choose a file',
    pdf_preview_title: 'PDF preview', bibtex: 'BibTeX', edit_bibtex: 'Edit the BibTeX', ref_saved: 'Reference saved',
    copy_key: 'copy the key', added_by_on: ' · {type} · added by {owner} on {date} · access: ',
    access_owner: 'full', access_write: 'read + write', access_read: 'read only', link: 'link', abstract: 'Abstract',
    delete_ref: 'Delete the reference', delete_ref_q: 'Permanently delete “{key}” and its PDF?', ref_deleted: 'Reference deleted',
    read_label: 'Read', read_personal: 'personal mark, only you see it',
    // add page
    add_title: 'Add references', import_bib: 'Import a .bib file', import_bib_hint: 'Export from JabRef, Zotero, Mendeley, Google Scholar…',
    import: 'Import', tags_apply: 'Tags to apply (optional)',
    skip_dup: 'skip duplicates (same DOI)', paste_bib: 'Paste BibTeX', by_doi: 'By DOI',
    doi_hint: 'Metadata is fetched from doi.org (the server needs Internet access).', doi_ph: '10.1371/journal.pntd.0001234 or https://doi.org/…',
    searching: 'Searching…', result: 'Result', n_added: { one: '{n} reference added', other: '{n} references added' },
    key_taken: ' (key “{key}” already used)', n_dup: { one: '{n} duplicate skipped', other: '{n} duplicates skipped' }, see: 'see',
    n_rejected: { one: '{n} entry rejected', other: '{n} entries rejected' }, nothing_import: 'Nothing to import.',
    paste_ph: '@article{key2024,\n  author = {Last, First},\n  title  = {Title},\n  year   = {2024},\n}',
    pdf_bulk_title: 'Import PDFs', pdf_bulk_hint: 'Each PDF is attached to the reference whose BibTeX key is the file name: Dupont2020.pdf → Dupont2020 (case is ignored).',
    pdf_bulk_drop: 'Drop PDF files here, or click to choose them', pdf_bulk_replace: 'replace existing PDFs', pdf_bulk_clear: 'Clear',
    pdf_bulk_go: { one: 'Attach {n} PDF', other: 'Attach {n} PDFs' }, pdf_bulk_result: '{ok} PDF(s) attached, {err} failed',
    col_file: 'File', col_size: 'Size', col_reference: 'Reference', col_status: 'Status',
    pdf_st_ready: 'ready', pdf_st_replace: 'will replace the current PDF', pdf_st_nomatch: 'no reference with this key',
    pdf_st_notpdf: 'not a .pdf file', pdf_st_readonly: 'read only: skipped', pdf_st_toobig: 'too big ({n} MB max)',
    pdf_st_dup: 'another file has the same key', pdf_st_exists: 'already has a PDF: skipped', pdf_st_sending: 'sending… {p} %',
    pdf_st_done: 'attached',
    // account
    account_title: 'My account', change_password: 'Change password', current_password: 'Current password',
    new_password_n: 'New password ({n} characters min.)', confirm: 'Confirm', change: 'Change',
    passwords_differ: 'The two passwords differ', password_changed_self: 'Password changed (your other sessions are logged out)',
    username_label: 'Username: ', email_label: 'E-mail: ', role_label: 'Role: ', role_admin_all: 'administrator (access to everything)',
    role_user: 'user', my_tags: 'Tags you have access to', my_tags_none: 'None yet: you only see the references you added.',
    my_tags_hint: 'Hover a tag to see the level (read only / read + write).',
    // admin
    admin_title: 'Administration', tab_access: 'Access by tag', tab_users: 'Accounts', tab_tags: 'Tags',
    lvl_none: '—', lvl_read: 'Read', lvl_write: 'Write', lvl_cell_title: '{user} · {tag}: click to change',
    set_all: 'Set “{lvl}” for every account', all_read: 'all R', all_write: 'all W', all_none: 'none',
    no_members: 'No non-administrator account. Create accounts in the “Accounts” tab.',
    no_admin_tags: 'No tag. Tag references, or create a tag below to prepare access.',
    col_tag: 'Tag', col_refs: 'Refs', col_for_all: 'For all', disabled: 'disabled',
    who_sees_what: 'Who sees what', filter_tags: 'Filter tags…',
    access_hint: 'An account sees the references it added, plus every reference carrying a tag where it has “Read” or “Write”. Write = edit the BibTeX, tags and PDF. Administrators see everything. Click a cell to change: — → Read → Write.',
    new_tag: 'new tag', create_tag: 'Create tag', bulk_title: 'Several tags × several accounts', accounts: 'Accounts', access: 'Access',
    bulk_tags_ph: 'or type tags (even new ones), comma separated', lvl_read_opt: 'Read', lvl_write_opt: 'Read + write', lvl_none_opt: 'Remove access',
    choose_tag_user: 'Choose at least one tag and one account', access_updated: 'Access updated', none_word: 'none',
    new_account_title: 'New account', username_ph: 'username', password_ph: 'password', full_name_ph: 'full name', email_ph: 'e-mail',
    role_user_opt: 'user', role_admin_opt: 'administrator', generate: 'generate', create: 'Create',
    account_created: 'Account “{name}” created — remember to send its password',
    after_create_hint: 'Then give it access to tags in the “Access by tag” tab.',
    role_changed: 'Role changed', account_enabled: 'Account enabled', account_disabled: 'Account disabled',
    col_username: 'Username', col_name: 'Name', col_email: 'E-mail', col_role: 'Role', col_active: 'Active',
    col_owned: 'Refs added', col_access: 'Access', you: ' (you)', everything: 'everything', own_refs_only: 'own references only',
    password_btn: 'Password', new_password_for: 'New password for {name}', password_n_min: 'Password ({n} characters min.)',
    sessions_logged_out: 'Their open sessions will be logged out.', password_changed: 'Password changed',
    delete_account_q: 'Delete the account “{name}”? Its references stay (visible to administrators and through their tags).',
    account_deleted: 'Account deleted', accounts_n: 'Accounts ({n})', level_write_title: 'read + write', level_read_title: 'read only',
    rename_tag_q: 'Rename “{name}”', new_name: 'New name', rename_merge_hint: 'If this name already exists, both tags are merged (references and access rights).',
    rename: 'Rename', tags_merged: 'Tags merged', tag_renamed: 'Tag renamed', rename_merge: 'Rename / merge',
    delete_tag_q: 'Delete the tag “{name}”? It is removed from {n} reference(s) and the access it gave disappears. The references stay.',
    tag_deleted: 'Tag deleted', tags_n: 'Tags ({n})', tags_stats: '{total} reference(s) in total, {untagged} without tag (visible only to their author and administrators).',
    col_references: 'References', col_accounts_access: 'Accounts with access', no_tag_admin: 'No tag.',
  },

  fr: {
    _name: 'Français',
    loading: 'Chargement…', cancel: 'Annuler', save: 'Enregistrer', add: 'Ajouter', apply: 'Appliquer', copy: 'Copier', copied: 'Copié',
    copy_failed: 'Copie impossible (navigateur non sécurisé)', delete: 'Supprimer', edit: 'Modifier', none_dash: '—',
    untitled: '(sans titre)', session_expired: 'Session expirée', upload_failed: "Échec de l'envoi",
    size_b: '{n} o', size_kb: '{n} Ko', size_mb: '{n} Mo',
    nav_refs: 'Références', nav_add: 'Ajouter', nav_admin: 'Administration', logout: 'Déconnexion', my_account: 'Mon compte',
    theme_auto: 'Auto', theme_light: 'Clair', theme_dark: 'Sombre',
    theme_label: 'Thème', theme_system: ' (suit le système)', lang_label: 'Langue', lang_auto: 'Auto',
    tagline: 'Bibliographie partagée', new_account: 'Nouveau compte', username: 'Identifiant', password: 'Mot de passe',
    full_name_opt: 'Nom complet (facultatif)', email_opt: 'E-mail (facultatif)', sign_in: 'Se connecter', create_my_account: 'Créer mon compte',
    register_hint: "Au moins {n} caractères. Vous ne verrez que vos propres références tant qu'un administrateur ne vous a pas donné accès à des tags.",
    create_account: 'Créer un compte', have_account: "J'ai déjà un compte",
    search_ph: 'Rechercher (titre, auteur, année, clé, DOI, tag…)', add_btn: '+ Ajouter', reload: 'Recharger', tags: 'Tags',
    no_tags_yet: 'aucun tag pour le moment', untagged_n: 'sans tag ({n})', match_any: 'au moins un', match_all: 'tous', clear: 'effacer',
    refs_count: { one: '{shown} / {n} référence', other: '{shown} / {n} références' },
    with_pdf: 'avec PDF', unread_only: 'non lues', columns: 'Colonnes', per_page: 'Par page',
    tag_display: "Tagger l'affichage ({n})", export_bib_n: 'Exporter .bib ({n})', export_all_title: 'Exporter toutes les références affichées (filtres appliqués)',
    checked_n: { one: '{n} cochée', other: '{n} cochées' }, tag_untag: 'Tagger / détagger', export_bib: 'Exporter .bib',
    mark_read: 'Marquer lu', mark_unread: 'Marquer non lu', delete_ellipsis: 'Supprimer…', delete_n_ellipsis: 'Supprimer ({n})…',
    delete_only_own: 'Vous ne pouvez supprimer que les références que vous avez ajoutées', uncheck_all: 'tout décocher',
    col_pdf: 'PDF', col_link: 'Lien', col_read: 'Lu', col_year: 'Année', col_authors: 'Auteurs', col_title: 'Titre', col_tags: 'Tags',
    col_key: 'Clé', col_owner: 'Ajouté par', col_added: 'Ajout',
    check_displayed: 'Cocher / décocher toutes les références affichées (toutes les pages)', open_pdf: 'Ouvrir le PDF', filter_on_tag: 'Filtrer sur ce tag',
    read_toggle: 'Lu / non lu (personnel)', no_match: 'Aucune référence ne correspond aux filtres.',
    empty_title: 'Aucune référence visible.', empty_hint: "Ajoutez-en (import .bib, BibTeX collé ou DOI), ou demandez à un administrateur l'accès à des tags.",
    add_refs: 'Ajouter des références', prev: '‹ Précédent', next: 'Suivant ›', page_n: 'Page {p} / {n}',
    tags_of_n: { one: 'Tags de {n} référence', other: 'Tags de {n} références' },
    add_label: 'Ajouter', remove_label: 'Retirer',
    tag_add_menu: 'Ajouter un tag', tag_remove_menu: 'Retirer un tag', tag_filter: 'Filtrer…', tag_filter_or_new: 'Filtrer ou taper un nouveau tag…',
    tag_create: 'créer', tag_none: 'Aucun tag', tag_none_type: "Tapez le nom d'un nouveau tag", tag_none_chosen: 'aucun tag choisi',
    bulk_tags_hint: 'Seules les références que vous pouvez modifier sont changées. Ajouter un tag partage la référence avec les comptes qui ont accès à ce tag.',
    n_changed: { one: '{n} référence modifiée', other: '{n} références modifiées' }, n_refused: ', {n} refusée(s) (droits insuffisants)',
    delete_n_q: { one: 'Supprimer {n} référence ?', other: 'Supprimer {n} références ?' },
    delete_final: 'Cette action est définitive.', delete_final_pdf: { one: 'Cette action est définitive, et efface aussi {n} PDF.', other: 'Cette action est définitive, et efface aussi {n} PDF.' },
    and_n_more: '… et {n} autres', delete_refused_hint: '{n} référence(s) cochée(s) ne seront pas supprimées : seuls leur auteur et les administrateurs peuvent le faire.',
    delete_forever: 'Supprimer définitivement', n_deleted: { one: '{n} référence supprimée', other: '{n} références supprimées' },
    n_marked_read: { one: '{n} marquée lue', other: '{n} marquées lues' }, n_marked_unread: { one: '{n} marquée non lue', other: '{n} marquées non lues' },
    back_refs: '← Références', ref_not_found: 'Référence introuvable ou non accessible.', back_list: '← Retour à la liste',
    no_tag_own: "Aucun tag : seuls vous (si vous l'avez ajoutée) et les administrateurs voient cette référence.",
    no_tag: 'Aucun tag', tag_share_hint: 'Ajouter un tag partage cette référence avec les comptes qui ont accès à ce tag.',
    pdf: 'PDF', no_pdf: 'Pas de PDF pour cette référence.', open: 'Ouvrir', preview_here: 'Aperçu ici', hide_preview: "Masquer l'aperçu",
    download: 'Télécharger', pdf_saved: 'PDF enregistré', pdf_deleted: 'PDF supprimé', delete_pdf_q: 'Supprimer le PDF de cette référence ?',
    replace_pdf_q: 'Remplacer le PDF actuel par « {name} » ?', pdf_too_big: 'PDF trop gros ({n} Mo max)',
    drop_replace: 'Glisser un PDF ici pour le remplacer, ou cliquer', drop_new: 'Glisser un PDF ici, ou cliquer pour choisir un fichier',
    pdf_preview_title: 'Aperçu du PDF', bibtex: 'BibTeX', edit_bibtex: 'Modifier le BibTeX', ref_saved: 'Référence enregistrée',
    copy_key: 'copier la clé', added_by_on: ' · {type} · ajoutée par {owner} le {date} · accès : ',
    access_owner: 'complet', access_write: 'lecture + écriture', access_read: 'lecture seule', link: 'lien', abstract: 'Résumé',
    delete_ref: 'Supprimer la référence', delete_ref_q: 'Supprimer définitivement « {key} » et son PDF ?', ref_deleted: 'Référence supprimée',
    read_label: 'Lu', read_personal: 'repère personnel, visible par vous seul',
    add_title: 'Ajouter des références', import_bib: 'Importer un fichier .bib', import_bib_hint: 'Export de JabRef, Zotero, Mendeley, Google Scholar…',
    import: 'Importer', tags_apply: 'Tags à appliquer (facultatif)',
    skip_dup: 'ignorer les doublons (même DOI)', paste_bib: 'Coller du BibTeX', by_doi: 'Par DOI',
    doi_hint: "Les métadonnées sont récupérées sur doi.org (le serveur doit avoir accès à Internet).", doi_ph: '10.1371/journal.pntd.0001234 ou https://doi.org/…',
    searching: 'Recherche…', result: 'Résultat', n_added: { one: '{n} référence ajoutée', other: '{n} références ajoutées' },
    key_taken: ' (clé « {key} » déjà prise)', n_dup: { one: '{n} doublon ignoré', other: '{n} doublons ignorés' }, see: 'voir',
    n_rejected: { one: '{n} entrée refusée', other: '{n} entrées refusées' }, nothing_import: 'Rien à importer.',
    paste_ph: '@article{cle2024,\n  author = {Nom, Prénom},\n  title  = {Titre},\n  year   = {2024},\n}',
    pdf_bulk_title: 'Importer des PDF', pdf_bulk_hint: 'Chaque PDF est associé à la référence dont la clé BibTeX est le nom du fichier : Dupont2020.pdf → Dupont2020 (majuscules ignorées).',
    pdf_bulk_drop: 'Glisser des PDF ici, ou cliquer pour les choisir', pdf_bulk_replace: 'remplacer les PDF existants', pdf_bulk_clear: 'Vider',
    pdf_bulk_go: { one: 'Associer {n} PDF', other: 'Associer {n} PDF' }, pdf_bulk_result: '{ok} PDF associé(s), {err} en échec',
    col_file: 'Fichier', col_size: 'Taille', col_reference: 'Référence', col_status: 'Statut',
    pdf_st_ready: 'prêt', pdf_st_replace: 'remplacera le PDF actuel', pdf_st_nomatch: 'aucune référence avec cette clé',
    pdf_st_notpdf: "pas un fichier .pdf", pdf_st_readonly: 'lecture seule : ignoré', pdf_st_toobig: 'trop gros ({n} Mo max)',
    pdf_st_dup: 'un autre fichier a la même clé', pdf_st_exists: 'a déjà un PDF : ignoré', pdf_st_sending: 'envoi… {p} %',
    pdf_st_done: 'associé',
    account_title: 'Mon compte', change_password: 'Changer de mot de passe', current_password: 'Mot de passe actuel',
    new_password_n: 'Nouveau mot de passe ({n} caractères min.)', confirm: 'Confirmer', change: 'Changer',
    passwords_differ: 'Les deux mots de passe diffèrent', password_changed_self: 'Mot de passe changé (vos autres sessions sont déconnectées)',
    username_label: 'Identifiant : ', email_label: 'E-mail : ', role_label: 'Rôle : ', role_admin_all: 'administrateur (accès à tout)',
    role_user: 'utilisateur', my_tags: 'Tags auxquels vous avez accès', my_tags_none: "Aucun pour l'instant : vous voyez seulement les références que vous avez ajoutées.",
    my_tags_hint: 'Survolez un tag pour voir le niveau (lecture seule / lecture + écriture).',
    admin_title: 'Administration', tab_access: 'Accès par tag', tab_users: 'Comptes', tab_tags: 'Tags',
    lvl_none: '—', lvl_read: 'Lecture', lvl_write: 'Écriture', lvl_cell_title: '{user} · {tag} : cliquer pour changer',
    set_all: 'Mettre « {lvl} » pour tous les comptes', all_read: 'tous L', all_write: 'tous É', all_none: 'aucun',
    no_members: "Aucun compte non administrateur. Créez des comptes dans l'onglet « Comptes ».",
    no_admin_tags: 'Aucun tag. Taguez des références, ou créez un tag ci-dessous pour préparer les accès.',
    col_tag: 'Tag', col_refs: 'Réf.', col_for_all: 'Pour tous', disabled: 'désactivé',
    who_sees_what: 'Qui voit quoi', filter_tags: 'Filtrer les tags…',
    access_hint: "Un compte voit les références qu'il a ajoutées, plus toutes celles qui portent un tag où il a « Lecture » ou « Écriture ». Écriture = modifier le BibTeX, les tags et le PDF. Les administrateurs voient tout. Cliquez sur une case pour changer : — → Lecture → Écriture.",
    new_tag: 'nouveau tag', create_tag: 'Créer le tag', bulk_title: 'Plusieurs tags × plusieurs comptes', accounts: 'Comptes', access: 'Accès',
    bulk_tags_ph: 'ou tapez des tags (même inexistants), séparés par des virgules', lvl_read_opt: 'Lecture', lvl_write_opt: 'Lecture + écriture', lvl_none_opt: "Retirer l'accès",
    choose_tag_user: 'Choisissez au moins un tag et un compte', access_updated: 'Accès mis à jour', none_word: 'aucun',
    new_account_title: 'Nouveau compte', username_ph: 'identifiant', password_ph: 'mot de passe', full_name_ph: 'nom complet', email_ph: 'e-mail',
    role_user_opt: 'utilisateur', role_admin_opt: 'administrateur', generate: 'générer', create: 'Créer',
    account_created: 'Compte « {name} » créé — pensez à lui transmettre son mot de passe',
    after_create_hint: "Après création, donnez-lui accès à des tags dans l'onglet « Accès par tag ».",
    role_changed: 'Rôle modifié', account_enabled: 'Compte réactivé', account_disabled: 'Compte désactivé',
    col_username: 'Identifiant', col_name: 'Nom', col_email: 'E-mail', col_role: 'Rôle', col_active: 'Actif',
    col_owned: 'Réf. ajoutées', col_access: 'Accès', you: ' (vous)', everything: 'tout', own_refs_only: 'ses références seulement',
    password_btn: 'Mot de passe', new_password_for: 'Nouveau mot de passe pour {name}', password_n_min: 'Mot de passe ({n} caractères min.)',
    sessions_logged_out: 'Ses sessions ouvertes seront déconnectées.', password_changed: 'Mot de passe changé',
    delete_account_q: 'Supprimer le compte « {name} » ? Ses références restent (visibles par les administrateurs et via leurs tags).',
    account_deleted: 'Compte supprimé', accounts_n: 'Comptes ({n})', level_write_title: 'lecture + écriture', level_read_title: 'lecture seule',
    rename_tag_q: 'Renommer « {name} »', new_name: 'Nouveau nom', rename_merge_hint: "Si ce nom existe déjà, les deux tags sont fusionnés (références et droits d'accès).",
    rename: 'Renommer', tags_merged: 'Tags fusionnés', tag_renamed: 'Tag renommé', rename_merge: 'Renommer / fusionner',
    delete_tag_q: 'Supprimer le tag « {name} » ? Il est retiré de {n} référence(s) et les accès donnés par ce tag disparaissent. Les références restent.',
    tag_deleted: 'Tag supprimé', tags_n: 'Tags ({n})', tags_stats: '{total} référence(s) au total, dont {untagged} sans tag (visibles seulement par leur auteur et les administrateurs).',
    col_references: 'Références', col_accounts_access: 'Comptes ayant accès', no_tag_admin: 'Aucun tag.',
  },
};

// plural rules: in French 0 and 1 are singular
const PLURAL = { fr: (n) => (n <= 1 ? 'one' : 'other'), en: (n) => (n === 1 ? 'one' : 'other') };

let LANG = 'en';

/** Saved choice ('fr', 'en', …) or 'auto' (follow the system). */
function langChoice() {
  try {
    const saved = localStorage.getItem('viberef-lang');
    if (saved && I18N[saved]) return saved;
  } catch (e) { /* no storage */ }
  return 'auto';
}

/** Language of the system / browser if VibeRef has it, otherwise English. */
function systemLang() {
  for (const l of navigator.languages || [navigator.language || '']) {
    const code = (l || '').slice(0, 2).toLowerCase();
    if (I18N[code]) return code;
  }
  return 'en';
}

function detectLang() {
  const choice = langChoice();
  return choice === 'auto' ? systemLang() : choice;
}

function t(key, vars) {
  let s = (I18N[LANG] && I18N[LANG][key]) || I18N.en[key];
  if (s === undefined) return key;
  if (typeof s === 'object') {
    const n = vars && typeof vars.n === 'number' ? vars.n : 0;
    s = s[(PLURAL[LANG] || PLURAL.en)(n)] || s.other;
  }
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] !== undefined ? vars[k] : m));
  return s;
}
