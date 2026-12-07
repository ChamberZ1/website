import { isGarageLive } from './garage';
import { getPosts } from './posts';
import { getBookmarks } from './bookmarks';
import { profile } from './profile';

// Homepage Explore cards and the sidebar links under Explore, in this order.
// Bookmarks, Archives and Garage appear by themselves when they have published content.
interface Section {
    label: string;
    href: string;
    summary: string;
    image?: string;
    /** SVG path on a 24-unit grid, shown when there is no image. */
    icon?: string;
}

export const youtube = profile.links.find(({ label }) => label === 'YouTube');

const sections: Section[] = [
    ...(youtube ? [{ ...youtube, summary: 'My YouTube channel.', image: '/assets/img/youtube-banner-800px.webp' }] : []),
    { label: '/Photography', href: '/photography', summary: 'Photo gallery.', image: '/assets/img/mtn-ridges1-800px.webp' },
    { label: '/Archives', href: '/archives', summary: 'Posts, write-ups and past projects.', icon: 'M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h7' },
    { label: '/Bookmarks', href: '/bookmarks', summary: 'Useful sites and tools.', icon: 'M7 4h10v16l-5-4-5 4z' },
    { label: '/Garage', href: '/garage', summary: 'My Honda Rebel 500 and its modifications.', icon: 'M3 10l9-6 9 6v10H3zM7 20v-7h10v7M7 16.5h10' },
];

export async function getLiveSections() {
    const ready: Record<string, boolean> = {
        ...(youtube ? { [youtube.href]: true } : {}),
        '/photography': true,
        '/bookmarks': (await getBookmarks()).length > 0,
        '/archives': (await getPosts()).length > 0,
        '/garage': await isGarageLive(),
    };
    return sections.filter(({ href }) => ready[href]);
}
