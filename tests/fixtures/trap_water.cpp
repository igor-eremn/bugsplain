int trap(vector<int> h) {
    int maxL = 0, maxR = 0, l = 0, r = h.size() - 1, res = 0;
    while (l <= r) {
        maxL = max(maxL, h[l]);
        maxR = max(maxR, h[r]);
        int level = min(maxL, maxR);
        res += max(0, level - h[l]);
        if (l != r) res += max(0, level - h[r]);
        l++;
        r--;
    }
    return res;
}
