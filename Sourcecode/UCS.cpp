#include<bits/stdc++.h>
#define N 500005
using namespace std;
const double INF = 1e18;
int n, m;
vector<pair<int,double>> adj[N];
struct Node {
    int id;
    string name;
    bool is_restaurant = false;
    double price = 0.0;
    double rating = 0.0;
};
unordered_map<int, Node> nodes;
int start_S; // Điểm xuất phát S
double max_price_B, min_rating_Q, max_distance_D; // Mức giá tối đa, rating tối thiểu, khoảng cách tối đa
int top_k = 3; // Tìm tối đa 3 quán nếu có thể
int parent[N];
double min_cost[N];
// Cấu trúc lưu kết quả của mỗi quán tìm được
struct SearchResult {
    int restaurant_id;
    double total_distance;
    vector<int> path;
};
vector<SearchResult> results;
void uniform_cost_search() {
    // Bước 1: Lọc tập các nhà hàng thỏa mãn ràng buộc Giá (<= B) và Rating (>= Q)
    unordered_set<int> valid_restaurant;
    for (const auto &[id, node]: nodes) {
        if (node.is_restaurant && node.price <= max_price_B && node.rating >= min_rating_Q) {
            valid_restaurant.insert(id);
        }
    }
    // Bước 2: Khởi tạo các cấu trúc dữ liệu cho UCS
    set<pair<double,int>> SET;
    SET.insert({0.0, start_S});
    for (int i = 1; i <= n ; i += 1) min_cost[i] = INF;
    min_cost[start_S] = 0.0;
    parent[start_S] = -1;

    // Bước 3: Vòng lặp tìm kiếm
    while (!SET.empty()) {
        pair<double, int> element = (*SET.begin());
        SET.erase(element);
        double curr_dist = element.first;
        int u = element.second;

        if (curr_dist > max_distance_D) {
            break;
        }

        // Bỏ qua nếu có đường đi tối ưu hơn tới u trước đó
        if (curr_dist > min_cost[u]) {
            continue;
        }

        // Kiểm tra xem u có là quán ăn hợp lệ không
        if (valid_restaurant.count(u)) {
            // Truy vết lại đường đi đến quán ăn u
            vector<int> path;
            int curr_node = u;
            while (curr_node != -1) {
                path.push_back(curr_node);
                if (curr_node == start_S) break;
                curr_node = parent[curr_node];
            }
            reverse(path.begin(), path.end());
            results.push_back({u, curr_dist, path});

            // Xóa khỏi tập chờ để không tính trùng nếu có cạnh trọng số 0
            valid_restaurant.erase(u);

            // Đã tìm đủ k quán gần nhất thì dừng lại
            if (results.size() == top_k) {
                break;
            }
        }

        // Mở rộng các đỉnh kề v của u
        for (auto edge: adj[u]) {
            int v = edge.first;
            double w = edge.second;
            double new_dist = curr_dist + w;

            // Chỉ xét tiếp nếu tổng quãng đường <= D và tốt hơn kỷ lục cũ của v
            if (new_dist <= max_distance_D) {
                if (new_dist < min_cost[v]) {
                    min_cost[v] = new_dist;
                    parent[v] = u;
                    SET.insert({new_dist, v});
                }
            }
        }
    }
}
int main() {
    ios::sync_with_stdio(0);
    cin.tie(0); cout.tie(0);
    // n là số địa điểm trên bản đồ
    // m là số đường đi nối 2 địa điểm trên bản đồ
    cin >> n >> m;
    for (int i = 1; i <= n; i += 1) {
        string name;
        bool is_restaurant = false;
        double price = 0.0;
        double rating = 0.0;
        cin >> name >> is_restaurant >> price >> rating;
        nodes[i] = {i, name, is_restaurant, price, rating};
    }
    // Thêm các cạnh vô hướng (2 chiều)
    for (int i = 1; i <= m; i += 1) {
        int u, v; double w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
        adj[v].push_back({u, w});
    }
    // Nhập thông số yêu cầu của người dùng
    cin >> start_S >> max_price_B >> min_rating_Q >> max_distance_D;
    uniform_cost_search();
    cout << "Tim thay " << results.size() << " quan phu hop" << "\n\n";
    for (int i = 0; i < results.size(); i += 1) {
        int id = results[i].restaurant_id;
        cout << i + 1 << ". " << nodes[id].name
             << " | Gia: " << nodes[id].price << "$"
             << " | Rating: " << nodes[id].rating
             << " | Quang duong: " << results[i].total_distance << " km" << "\n";

        cout << "   Lo trinh: ";
        for (int j = 0; j < results[i].path.size(); j += 1) {
            cout << results[i].path[j] << (j + 1 < results[i].path.size() ? " -> " : "\n\n");
        }
    }
}
/*
========================
Test 1:

7 8
Diem_Xuat_Phat 0 0 0
Nga_Tu_A 0 0 0
Bun_Cha_B 1 35 4.8
Pho_Dat_C 1 120 4.9
Com_Tam_D 1 40 4.5
Lau_Xa_E 1 45 4.7
Banh_Mi_Te_F 1 20 3.2
1 2 0.5
2 3 0.8
1 4 0.4
1 5 2.5
2 5 1.2
5 6 3.0
1 7 0.6
3 6 1.5
1 50 4.0 3.0
========================
Test 2:

4 3
Start 0 0 0
Quan_1 1 60 4.8
Quan_2 1 30 3.5
Quan_3 1 40 4.5
1 2 1.0
1 3 1.0
1 4 5.5
1 50 4.0 5.0
========================
Test 3:

4 2
Start 0 0 0
Quan_Gan 1 30 4.5
Nga_Tu_Co_Lap 0 0 0
Quan_Bi_Co_Lap 1 25 4.9
1 2 1.2
3 4 0.5
1 50 4.0 10.0
=========================
*/
